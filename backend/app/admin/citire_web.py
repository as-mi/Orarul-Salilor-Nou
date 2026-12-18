"""Acțiunea „Citire de pe site”: linkurile FMI → citire (OCR) → coada de verificare → import.

Citirea propriu-zisă o face serviciul `cititor` (`app.citire_web.worker`), fiindcă durează minute
și are nevoie de Chromium. Aici doar se cere, se urmărește, se corectează și se importă, prin
aceeași cale ca un CSV încărcat. Nimic nu pornește singur.
"""
from __future__ import annotations

import hashlib
import io
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..citire_web import site_fmi
from ..citire_web.csv_din_citire import csv_din_randuri
from ..citire_web.linkuri import valideaza_link
from ..citire_web.memorie import Observatie, Tinta, invata, relevanta
from ..citire_web.worker import director_citire, etape_citire
from ..db.engine import get_db
from ..db.models import CitireRand, CitireWeb, CorecturaOcr
from ..domain.an_universitar import valideaza_an
from ..importuri.csv_orar import Problema, construieste_plan
from ..importuri.tutoriate import aplica_tutoriate, completeaza_locuri, planifica_tutoriate, sali_din_tabel
from .deps import cere_permisiune
from .incarcare import aplica_plan, previzualizare_plan

log = logging.getLogger(__name__)
router = APIRouter(tags=["admin: citire de pe site"])
#: Pornirea unei citiri și importul ei; coada de verificare e deschisă și pentru „review”.
INCARCARE = [Depends(cere_permisiune("incarcare"))]

#: Sub pragul ăsta o activitate intră în coada de verificare, ca în aplicația veche.
PRAG_INCREDERE = 0.75
CAMPURI = (
    "formatiune", "zi", "ore", "profesor", "materie", "tip", "frecventa", "saptamani", "semigrupa", "sala", "sectiune",
)


def _nesigur():  # noqa: ANN202  # expresie SQL
    return or_(CitireRand.incredere < PRAG_INCREDERE, CitireRand.nesigure != "", CitireRand.materie == "")


def _citire(db: Session, id_citire: int) -> CitireWeb:
    c = db.get(CitireWeb, id_citire)
    if c is None:
        raise HTTPException(404, "citirea nu există")
    return c


def _gata(db: Session, id_citire: int) -> CitireWeb:
    c = _citire(db, id_citire)
    if c.stare != "gata":
        raise HTTPException(409, "citirea nu s-a terminat")
    return c


def _rand_json(r: CitireRand) -> dict:
    return {
        "id": r.id_rand,
        "fel": r.fel,
        **{c: getattr(r, c) for c in CAMPURI},
        "incredere": round(r.incredere, 3),
        "nesigure": [x for x in r.nesigure.split(",") if x],
        "pagina": r.pagina,
        "confirmat": r.confirmat,
        "omis": r.omis,
        # câmpurile completate sau confirmate din corecturile de la importurile trecute
        "invatate": [x for x in r.invatate.split(",") if x],
    }


def _secunde(de_la: datetime | None, pana_la: datetime | None) -> int | None:
    return max(0, int((pana_la - de_la).total_seconds())) if de_la and pana_la else None


def _de_la_ultimul_pas(jurnal: str | None, acum: datetime) -> int | None:
    """Câte secunde au trecut de la ultima linie a jurnalului („HH:MM:SS …”, ora serverului)."""
    try:
        h, m, s = (int(x) for x in (jurnal or "").rsplit("\n", 1)[-1][:8].split(":"))
    except ValueError:
        return None
    return (acum.hour * 3600 + acum.minute * 60 + acum.second - (h * 3600 + m * 60 + s)) % 86400


def _citire_json(db: Session, c: CitireWeb, cu_jurnal: bool = True) -> dict:
    """`cu_jurnal=False` (lista): jurnalul doar pentru citirile în curs, ca lista să rămână mică."""
    baza = select(func.count()).select_from(CitireRand).where(CitireRand.id_citire == c.id_citire)
    acum = datetime.now()
    return {
        "id": c.id_citire,
        "an": c.an_univ,
        "semestru": c.semestru,
        "url_grupe": c.url_grupe,
        "url_profesori": c.url_profesori,
        "url_tutoriate": c.url_tutoriate,
        "sali_tabel": len(sali_din_tabel(c)),
        "stare": c.stare,
        "progres": c.progres,
        "etapa": c.etapa,
        "etape": list(etape_citire(bool(c.url_tutoriate))),
        "pas": c.pas,
        "total": c.total,
        "jurnal": (c.jurnal or "").split("\n") if c.jurnal and (cu_jurnal or c.stare == "ruleaza") else [],
        "inceput_la": c.inceput_la.isoformat() if c.inceput_la else None,
        # duratele le calculează serverul: ora lui și a browserului pot fi în fusuri diferite
        "durata_s": _secunde(
            c.creat_la if c.stare == "asteapta" else c.inceput_la,
            c.terminat_la or (acum if c.stare in ("asteapta", "ruleaza") else None),
        ),
        "ultimul_pas_s": _de_la_ultimul_pas(c.jurnal, acum) if c.stare == "ruleaza" else None,
        "eroare": c.eroare,
        "raport": [x for x in (c.raport or "").split("\n") if x],
        "creat_la": c.creat_la.isoformat(),
        "terminat_la": c.terminat_la.isoformat() if c.terminat_la else None,
        "creat_de": c.creat_de,
        "randuri": db.scalar(baza) or 0,
        "omise": db.scalar(baza.where(CitireRand.omis.is_(True))) or 0,
        "de_verificat": db.scalar(
            baza.where(_nesigur(), CitireRand.confirmat.is_(False), CitireRand.omis.is_(False))
        ) or 0,
    }


@router.get("/citire-web/linkuri", dependencies=INCARCARE)
def linkuri() -> dict:
    """Ce publică acum FMI. Se citește doar când apasă adminul, nu periodic."""
    try:
        stare = site_fmi.parseaza(site_fmi.descarca())
    except Exception as e:  # noqa: BLE001  # rețeaua sau site-ul: mesaj pentru admin
        raise HTTPException(502, f"pagina FMI nu se poate citi: {e}") from e
    semestre: dict[int, dict[str, Any]] = {}
    for s in stare.surse:
        rand = semestre.setdefault(s.semestru, {"semestru": s.semestru})
        rand[s.fel] = {"url": s.url, "actualizat": s.actualizat.isoformat() if s.actualizat else None}
    return {
        "url": site_fmi.URL_ORAR,
        "semestre": [semestre[k] for k in sorted(semestre, reverse=True)],
        "semestru_curent": stare.semestru_curent,
        "avertismente": stare.avertismente,
    }


class CerereCitire(BaseModel):
    an: str
    semestru: int
    url_grupe: str
    url_profesori: str
    #: Opțional: orarul tutoriatelor.
    url_tutoriate: str | None = None


@router.post("/citire-web")
def porneste(cerere: CerereCitire, db: Session = Depends(get_db), user: dict = Depends(cere_permisiune("incarcare"))) -> dict:
    try:
        valideaza_an(cerere.an)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if cerere.semestru not in (1, 2):
        raise HTTPException(422, "semestrul trebuie să fie 1 sau 2")
    tutoriate = (cerere.url_tutoriate or "").strip() or None
    linkuri_cerute = [("grupelor", cerere.url_grupe), ("profesorilor", cerere.url_profesori)]
    if tutoriate:
        linkuri_cerute.append(("tutoriatelor", tutoriate))
    for eticheta, url in linkuri_cerute:
        if eroare := valideaza_link(url):
            raise HTTPException(422, f"orarul {eticheta}: {eroare}")
    if db.scalar(select(CitireWeb).where(CitireWeb.stare.in_(("asteapta", "ruleaza"))).limit(1)):
        raise HTTPException(409, "o citire e deja în curs; așteaptă să se termine")
    c = CitireWeb(
        an_univ=cerere.an.strip(),
        semestru=cerere.semestru,
        url_grupe=cerere.url_grupe.strip(),
        url_profesori=cerere.url_profesori.strip(),
        url_tutoriate=tutoriate,
        stare="asteapta",
        progres="așteaptă serviciul cititor",
        creat_la=datetime.now().replace(microsecond=0),
        creat_de=(user.get("nume") or user.get("email") or "")[:120] or None,
    )
    db.add(c)
    db.commit()
    return _citire_json(db, c)


@router.get("/citire-web")
def istoric(db: Session = Depends(get_db)) -> list[dict]:
    return [
        _citire_json(db, c, cu_jurnal=False)
        for c in db.scalars(select(CitireWeb).order_by(CitireWeb.id_citire.desc()).limit(20))
    ]


@router.get("/citire-web/{id_citire}")
def stare(id_citire: int, db: Session = Depends(get_db)) -> dict:
    return _citire_json(db, _citire(db, id_citire))


@router.get("/citire-web/{id_citire}/coada")
def coada(id_citire: int, toate: bool = False, db: Session = Depends(get_db)) -> dict:
    """Rândurile de verificat (nesigure, neconfirmate, neomise), grupate pe pagină.
    Cu `toate=true`, și cele deja confirmate sau omise."""
    _gata(db, id_citire)
    q = select(CitireRand).where(CitireRand.id_citire == id_citire, _nesigur())
    if not toate:
        q = q.where(CitireRand.confirmat.is_(False), CitireRand.omis.is_(False))
    pagini: dict[str, dict] = {}
    for r in db.scalars(q.order_by(CitireRand.pagina, CitireRand.id_rand)):
        p = pagini.setdefault(
            r.pagina, {"pagina": r.pagina, "formatiune": r.formatiune, "fel": r.fel, "randuri": []}
        )
        p["randuri"].append(_rand_json(r))
    return {"prag": PRAG_INCREDERE, "pagini": list(pagini.values())}


class CorecturaRand(BaseModel):
    formatiune: str | None = None
    zi: str | None = None
    ore: str | None = None
    profesor: str | None = None
    materie: str | None = None
    tip: str | None = None
    frecventa: str | None = None
    saptamani: str | None = None
    semigrupa: str | None = None
    sala: str | None = None
    sectiune: str | None = None
    confirmat: bool | None = None
    omis: bool | None = None


@router.put("/citire-web/{id_citire}/rand/{id_rand}")
def corecteaza(id_citire: int, id_rand: int, corectura: CorecturaRand, db: Session = Depends(get_db)) -> dict:
    """Corectează câmpurile unui rând. O corectură îl confirmă, dacă nu se spune altfel."""
    _gata(db, id_citire)
    r = db.get(CitireRand, id_rand)
    if r is None or r.id_citire != id_citire:
        raise HTTPException(404, "rândul nu există")
    date = corectura.model_dump(exclude_none=True)
    schimbat = False
    for camp in CAMPURI:
        if camp in date:
            setattr(r, camp, " ".join(str(date[camp]).split()))
            schimbat = True
    if schimbat:
        r.nesigure = ""
        r.confirmat = True
    if "confirmat" in date:
        r.confirmat = date["confirmat"]
    if "omis" in date:
        r.omis = date["omis"]
    db.commit()
    return _rand_json(r)


@router.post("/citire-web/{id_citire}/confirma-toate")
def confirma_toate(id_citire: int, db: Session = Depends(get_db)) -> dict:
    _gata(db, id_citire)
    n = 0
    for r in db.scalars(
        select(CitireRand).where(
            CitireRand.id_citire == id_citire, CitireRand.confirmat.is_(False), CitireRand.omis.is_(False)
        )
    ):
        r.confirmat = True
        n += 1
    db.commit()
    return {"confirmate": n}


@router.get("/citire-web/{id_citire}/decupaj/{id_rand}")
def decupaj(id_citire: int, id_rand: int, db: Session = Depends(get_db)) -> Response:
    """Celula rândului, tăiată din captura paginii, ca adminul să vadă ce scrie de fapt."""
    from PIL import Image

    r = db.get(CitireRand, id_rand)
    if r is None or r.id_citire != id_citire or not r.pagina or not r.bbox:
        raise HTTPException(404, "decupajul nu există")
    radacina = director_citire(id_citire).resolve()
    cale = (radacina / r.pagina).resolve()
    if radacina not in cale.parents or not cale.is_file():
        raise HTTPException(404, "captura paginii nu mai există")
    try:
        x0, y0, x1, y1 = (int(v) for v in r.bbox.split(","))
    except ValueError as e:
        raise HTTPException(404, "decupajul nu există") from e
    margine = 12
    with Image.open(cale) as im:
        bucata = im.crop((max(0, x0 - margine), max(0, y0 - margine), x1 + margine, y1 + margine))
        iesire = io.BytesIO()
        bucata.save(iesire, format="PNG")
    return Response(iesire.getvalue(), media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


def _randuri(db: Session, id_citire: int) -> list[CitireRand]:
    return list(
        db.scalars(select(CitireRand).where(CitireRand.id_citire == id_citire).order_by(CitireRand.id_rand))
    )


@router.get("/citire-web/{id_citire}/export.csv", dependencies=INCARCARE)
def export_csv(id_citire: int, db: Session = Depends(get_db)) -> Response:
    c = _gata(db, id_citire)
    text, _ = csv_din_randuri(_randuri(db, id_citire))
    nume = f"citire-{c.an_univ}-sem{c.semestru}-{c.id_citire}.csv"
    return Response(
        text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{nume}"'}
    )


def _plan(db: Session, c: CitireWeb):  # noqa: ANN202
    text, fara_materie = csv_din_randuri(_randuri(db, c.id_citire))
    plan = construieste_plan(text)
    if fara_materie:
        plan.avertismente.insert(
            0,
            Problema(0, "materie", f"{fara_materie} activități fără materie au rămas pe dinafară; "
                     "corectează-le în coada de verificare ca să intre în import"),
        )
    return plan, text


def _extra(c: CitireWeb, plan_tut) -> dict:  # noqa: ANN001
    return {
        "tutoriate": {"de_aplicat": len(plan_tut.tutoriate), "avertismente": plan_tut.avertismente}
        if c.url_tutoriate else None,
        "sali_tabel": len(sali_din_tabel(c)),
    }


@router.post("/citire-web/{id_citire}/previzualizare", dependencies=INCARCARE)
def previzualizare(id_citire: int, db: Session = Depends(get_db)) -> dict:
    c = _gata(db, id_citire)
    plan, _ = _plan(db, c)
    rezultat = previzualizare_plan(db, plan, c.an_univ, c.semestru, f"citire web #{c.id_citire}")
    return {**rezultat, **_extra(c, planifica_tutoriate(_randuri(db, c.id_citire)))}


@router.post("/citire-web/{id_citire}/aplica", dependencies=INCARCARE)
def aplica(id_citire: int, db: Session = Depends(get_db)) -> dict:
    c = _gata(db, id_citire)
    plan, text = _plan(db, c)
    plan_tut = planifica_tutoriate(_randuri(db, c.id_citire))
    amprenta = hashlib.sha256(text.encode()).hexdigest()
    rezultat = aplica_plan(db, plan, c.an_univ, c.semestru, c.url_grupe, amprenta, text, fel="web")
    # Orarul a intrat: ce a corectat adminul pe rândurile importate rămâne în memoria corecturilor,
    # pentru citirile următoare. Un eșec aici nu strică importul.
    try:
        invatate = invata(db, c.id_citire, _randuri(db, c.id_citire))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        log.exception("citirea %s: memoria corecturilor nu s-a actualizat", c.id_citire)
        invatate = None
    rezultat = {**rezultat, "invatate": invatate}
    # Orarul e deja salvat (aplica_plan face commit); urmează sălile din tabel și tutoriatele.
    # Dacă pasul ăsta cade, orarul rămâne aplicat și adminul află ce n-a mers, nu un 500.
    try:
        locuri = completeaza_locuri(db, sali_din_tabel(c))
        tutoriate = aplica_tutoriate(db, c, plan_tut) if c.url_tutoriate else None
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        log.exception("citirea %s: locurile sălilor / tutoriatele nu s-au aplicat", c.id_citire)
        return {
            **rezultat, **_extra(c, plan_tut), "locuri": None, "tutoriate_aplicate": None,
            "eroare_extra": "Orarul a fost aplicat, dar locurile sălilor și tutoriatele nu (eroare la salvare; "
            "detaliile sunt în jurnalul serverului). Poți încerca din nou „Aplică”.",
        }
    return {**rezultat, **_extra(c, plan_tut), "locuri": locuri, "tutoriate_aplicate": tutoriate}


# ---------------------------------------------------------------- memoria corecturilor


@router.get("/citire-web-memorie", dependencies=INCARCARE)
def memorie(db: Session = Depends(get_db)) -> dict:
    """Ce a învățat citirea din importuri: perechile citit → corect, adunate peste citiri, cu
    greutatea lor pentru o citire nouă în perioada ultimei citiri (vezi `memorie.relevanta`).
    Confirmările (o valoare nesigură lăsată așa) apar cu `corect == citit`."""
    ultima = db.scalars(select(CitireWeb).order_by(CitireWeb.creat_la.desc(), CitireWeb.id_citire.desc()).limit(1)).first()
    tinta = Tinta(ultima.an_univ, ultima.semestru, datetime.now()) if ultima else None
    rows = db.execute(
        select(
            CorecturaOcr.camp, CorecturaOcr.citit, CorecturaOcr.corect, CorecturaOcr.context, CorecturaOcr.nr,
            CorecturaOcr.id_citire, CitireWeb.an_univ, CitireWeb.semestru, CitireWeb.creat_la, CorecturaOcr.invatat_la,
        ).join(CitireWeb, CitireWeb.id_citire == CorecturaOcr.id_citire)
    ).all()
    perechi: dict[tuple[str, str, str], dict] = {}
    for *obs, invatat_la in rows:
        o = Observatie(*obs)
        x = perechi.setdefault((o.camp, o.citit, o.corect), {
            "camp": o.camp, "citit": o.citit, "corect": o.corect, "aparitii": 0, "greutate": 0.0,
            "_citiri": set(), "_perioade": set(), "_ultima": None,
        })
        x["aparitii"] += o.nr
        x["greutate"] += o.nr * relevanta(o, tinta)
        x["_citiri"].add(o.id_citire)
        x["_perioade"].add((o.an_univ, o.semestru))
        x["_ultima"] = max(filter(None, (x["_ultima"], invatat_la)), default=None)
    corecturi = sorted(
        (
            {
                **{k: v for k, v in x.items() if not k.startswith("_")},
                "greutate": round(x["greutate"], 2),
                "citiri": len(x["_citiri"]),
                "perioade": [f"{an} · sem. {sem}" for an, sem in sorted(x["_perioade"], reverse=True)],
                "ultima": x["_ultima"].isoformat(timespec="minutes") if x["_ultima"] else None,
            }
            for x in perechi.values()
        ),
        key=lambda x: (-x["greutate"], x["camp"], x["citit"]),
    )
    return {
        "tinta": {"an": tinta.an_univ, "semestru": tinta.semestru} if tinta else None,
        "corecturi": [x for x in corecturi if x["citit"] != x["corect"]],
        "confirmari": sum(1 for x in corecturi if x["citit"] == x["corect"]),
    }


class UitaCorectura(BaseModel):
    camp: str
    citit: str
    corect: str


@router.post("/citire-web-memorie/uita", dependencies=INCARCARE)
def uita(c: UitaCorectura, db: Session = Depends(get_db)) -> dict:
    """Șterge o corectură învățată greșit (din toate citirile)."""
    n = db.execute(
        delete(CorecturaOcr).where(
            CorecturaOcr.camp == c.camp, CorecturaOcr.citit == c.citit, CorecturaOcr.corect == c.corect
        )
    ).rowcount
    db.commit()
    if not n:
        raise HTTPException(404, "corectura nu există")
    return {"sterse": n}
