"""Acțiunea „Structura anului”: calendarul anului universitar și săptămânile rezultate."""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import ca_perioade, perioade_an
from ..db.models import StructuraAn
from ..db.vocabular import FELURI_PERIOADA, PENTRU, SAPTAMANI_PE_SEMESTRU
from ..domain.an_universitar import ani_de_urmarit, limite_an, stare_termen, valideaza_an
from ..domain.saptamani import ce_lipseste, saptamani_pe_semestre
from ..domain.slug import fara_diacritice
from ..importuri.csv_orar import EroareFisier, decodeaza

router = APIRouter(tags=["admin: structura anului"])


class PerioadaIn(BaseModel):
    an_univ: str
    fel: str
    semestru: int | None = None
    nume: str | None = Field(default=None, max_length=80)
    data_inceput: date
    data_sfarsit: date
    saptamana: int | None = None
    pentru: str = "toti"


def _valideaza(p: PerioadaIn) -> list[str]:
    erori: list[str] = []
    try:
        minim, maxim = limite_an(p.an_univ)
    except ValueError as e:
        return [str(e)]
    if p.fel not in FELURI_PERIOADA:
        erori.append(f"felul trebuie să fie unul din {', '.join(FELURI_PERIOADA)}")
    if p.pentru not in PENTRU:
        erori.append(f"„pentru” trebuie să fie unul din {', '.join(PENTRU)}")
    if p.semestru not in (None, 1, 2):
        erori.append("semestrul trebuie să fie 1, 2 sau gol (tot anul)")
    if p.fel == "didactica" and p.semestru is None:
        erori.append("activitatea didactică trebuie să aibă semestrul")
    if p.data_inceput > p.data_sfarsit:
        erori.append("data de început trebuie să fie înaintea celei de sfârșit")
    if not (minim <= p.data_inceput and p.data_sfarsit <= maxim):
        erori.append(
            f"perioadele anului {p.an_univ} trebuie să cadă între {minim:%d.%m.%Y} și {maxim:%d.%m.%Y}"
        )
    if p.saptamana is not None:
        if p.fel != "didactica":
            erori.append("săptămâna explicită se poate pune doar la activitatea didactică")
        elif not 1 <= p.saptamana <= SAPTAMANI_PE_SEMESTRU:
            erori.append(f"săptămâna trebuie să fie între 1 și {SAPTAMANI_PE_SEMESTRU}")
    return erori


def _structura(db: Session, an: str) -> dict:
    try:
        minim, maxim = limite_an(an)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    randuri = perioade_an(db, an)
    perioade = ca_perioade(randuri)
    lipsa = ce_lipseste(perioade)
    t = stare_termen(an, date.today(), configurat=not lipsa)
    return {
        "an": an,
        "limite": {"min": minim.isoformat(), "max": maxim.isoformat()},
        "perioade": [
            {
                "id": r.id,
                "fel": r.fel,
                "semestru": r.semestru,
                "nume": r.nume,
                "data_inceput": r.data_inceput.isoformat(),
                "data_sfarsit": r.data_sfarsit.isoformat(),
                "saptamana": r.saptamana,
                "pentru": r.pentru,
            }
            for r in randuri
        ],
        "lipsa": lipsa,
        "configurat": not lipsa,
        "saptamani": [
            {
                "semestru": s.semestru,
                "numar": s.numar,
                "paritate": s.paritate.value,
                "intervale": [[a.isoformat(), b.isoformat()] for a, b in s.intervale],
                "zile": s.zile,
            }
            for s in saptamani_pe_semestre(perioade)
        ],
        "termen": _termen(t),
        "vocabular": {"feluri": FELURI_PERIOADA, "pentru": PENTRU},
    }


def _termen(t) -> dict:  # noqa: ANN001
    return {
        "an": t.an,
        "termen": t.termen.isoformat(),
        "zile_ramase": t.zile_ramase,
        "configurat": t.configurat,
        "stare": t.stare,
    }


def termene(db: Session, azi: date) -> list[dict]:
    """Starea termenului pentru anii care contează azi (folosit și de Overview)."""
    return [
        _termen(stare_termen(an, azi, configurat=not ce_lipseste(ca_perioade(perioade_an(db, an)))))
        for an in ani_de_urmarit(azi)
    ]


@router.get("/structura/ani")
def ani(db: Session = Depends(get_db)) -> dict:
    azi = date.today()
    din_baza = set(db.scalars(select(StructuraAn.an_univ).distinct()))
    toti = sorted(din_baza | set(ani_de_urmarit(azi)), reverse=True)
    return {
        "azi": azi.isoformat(),
        "ani": [
            {"an": an, "lipsa": ce_lipseste(ca_perioade(perioade_an(db, an)))} for an in toti
        ],
        "termene": termene(db, azi),
    }


@router.get("/structura")
def structura(an: str = Query(...), db: Session = Depends(get_db)) -> dict:
    return _structura(db, an)


def _salveaza(db: Session, rand: StructuraAn, p: PerioadaIn) -> dict:
    if erori := _valideaza(p):
        raise HTTPException(422, "; ".join(erori))
    rand.an_univ = p.an_univ
    rand.fel = p.fel
    rand.semestru = p.semestru
    rand.nume = (p.nume or "").strip() or None
    rand.data_inceput = p.data_inceput
    rand.data_sfarsit = p.data_sfarsit
    rand.saptamana = p.saptamana
    rand.pentru = p.pentru
    db.add(rand)
    db.commit()
    return _structura(db, p.an_univ)


@router.post("/structura/perioade")
def adauga(p: PerioadaIn, db: Session = Depends(get_db)) -> dict:
    return _salveaza(db, StructuraAn(), p)


@router.put("/structura/perioade/{id_perioada}")
def modifica(id_perioada: int, p: PerioadaIn, db: Session = Depends(get_db)) -> dict:
    rand = db.get(StructuraAn, id_perioada)
    if rand is None:
        raise HTTPException(404, "perioada nu există")
    return _salveaza(db, rand, p)


@router.delete("/structura/perioade/{id_perioada}")
def sterge(id_perioada: int, db: Session = Depends(get_db)) -> dict:
    rand = db.get(StructuraAn, id_perioada)
    if rand is None:
        raise HTTPException(404, "perioada nu există")
    an = rand.an_univ
    db.delete(rand)
    db.commit()
    return _structura(db, an)


# ---------------------------------------------------------------- import din CSV

COLOANE_CSV = ("fel", "semestru", "nume", "inceput", "sfarsit", "saptamana", "pentru")

_ALIASURI_CSV = {
    "fel": "fel", "tip": "fel", "tipul": "fel", "perioada": "fel",
    "semestru": "semestru", "sem": "semestru", "semestrul": "semestru",
    "nume": "nume", "denumire": "nume", "descriere": "nume",
    "inceput": "inceput", "data_inceput": "inceput", "de_la": "inceput", "start": "inceput", "din": "inceput",
    "sfarsit": "sfarsit", "data_sfarsit": "sfarsit", "pana_la": "sfarsit", "final": "sfarsit", "pana": "sfarsit",
    "saptamana": "saptamana", "sapt": "saptamana", "saptamana_fixa": "saptamana",
    "pentru": "pentru", "ani": "pentru", "anii": "pentru",
}

#: Prea multe erori nu se mai citesc; primele spun destul ce e greșit în fișier.
_MAX_ERORI = 15


def _cheie(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", fara_diacritice(text).lower()).strip("_")


def _din_vocabular(valoare: str, vocabular: dict[str, str]) -> str | None:
    """Cheia (`vacanta`) sau eticheta (`Vacanță`), cu sau fără diacritice."""
    k = _cheie(valoare)
    for cheie, eticheta in vocabular.items():
        if k in (cheie, _cheie(eticheta)):
            return cheie
    return None


def sablon_csv(an: str) -> str:
    """Un an întreg și complet, ca model: săptămâni întregi de luni până duminică, 14 pe
    fiecare semestru, din prima luni din octombrie. Se importă așa cum e și apoi se ajustează."""
    y = valideaza_an(an)

    def luni_din(zi: date) -> date:
        return zi + timedelta(days=-zi.weekday() % 7)

    randuri: list[tuple[str, ...]] = []

    def pune(fel: str, sem: str, nume: str, start: date, saptamani: int, pentru: str = "toti") -> date:
        sfarsit = start + timedelta(weeks=saptamani, days=-1)
        randuri.append((fel, sem, nume, f"{start:%d.%m.%Y}", f"{sfarsit:%d.%m.%Y}", "", pentru))
        return sfarsit + timedelta(days=1)

    zi = pune("didactica", "1", "", luni_din(date(y, 10, 1)), 12)
    zi = pune("vacanta", "1", "Vacanța de iarnă", zi, 2)
    zi = pune("didactica", "1", "", zi, 2)
    zi = pune("sesiune", "1", "Sesiunea de iarnă", zi, 3)
    zi = pune("vacanta", "", "Vacanța intersemestrială", zi, 1)
    zi = pune("didactica", "2", "", zi, 14)
    zi = pune("sesiune", "2", "Sesiunea de vară", zi, 3)
    pune("licenta", "2", "", zi, 2)
    pune("restante", "", "", luni_din(date(y + 1, 9, 1)), 2)
    return "\n".join(";".join(r) for r in [COLOANE_CSV, *randuri]) + "\n"


def _data(text: str) -> date:
    for forma in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, forma).date()
        except ValueError:
            continue
    raise ValueError(f"data „{text}” nu e de forma zz.ll.aaaa")


def citeste_csv(text: str, an: str) -> tuple[list[PerioadaIn], list[str]]:
    """Perioadele din fișier, validate ca la adăugarea de mână, și erorile pe rânduri."""
    if not text.strip():
        raise EroareFisier("fișierul e gol")
    delim = max((";", ",", "\t"), key=text.splitlines()[0].count)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    antet = [_ALIASURI_CSV.get(_cheie(c), _cheie(c)) for c in next(reader)]
    lipsa = [c for c in ("fel", "inceput", "sfarsit") if c not in antet]
    if lipsa:
        raise EroareFisier(f"lipsesc coloanele: {', '.join(lipsa)} (antetul: {';'.join(COLOANE_CSV)})")

    perioade: list[PerioadaIn] = []
    erori: list[str] = []
    for nr, rand in enumerate(reader, start=2):
        if not any(c.strip() for c in rand):
            continue
        d = {antet[i]: (rand[i] if i < len(rand) else "").strip() for i in range(len(antet))}
        greseli: list[str] = []
        fel = _din_vocabular(d["fel"], FELURI_PERIOADA)
        if fel is None:
            greseli.append(f"fel necunoscut „{d['fel']}” ({', '.join(FELURI_PERIOADA)})")
        pentru = _din_vocabular(d.get("pentru") or "toti", PENTRU)
        if pentru is None:
            greseli.append(f"„pentru” necunoscut „{d['pentru']}” ({', '.join(PENTRU)})")
        semestru = {"": None, "1": 1, "i": 1, "2": 2, "ii": 2, "tot_anul": None}.get(_cheie(d.get("semestru", "")), 0)
        if semestru == 0:
            greseli.append(f"semestrul „{d['semestru']}” trebuie să fie 1, 2 sau gol")
        saptamana: int | None = None
        if d.get("saptamana"):
            if d["saptamana"].isdigit():
                saptamana = int(d["saptamana"])
            else:
                greseli.append(f"săptămâna „{d['saptamana']}” nu e un număr")
        try:
            inceput, sfarsit = _data(d["inceput"]), _data(d["sfarsit"])
        except ValueError as e:
            greseli.append(str(e))
        if not greseli:
            p = PerioadaIn(
                an_univ=an, fel=fel, semestru=semestru, nume=(d.get("nume") or None) and d["nume"][:80],
                data_inceput=inceput, data_sfarsit=sfarsit, saptamana=saptamana, pentru=pentru,
            )
            greseli = _valideaza(p)
            if not greseli:
                perioade.append(p)
        erori.extend(f"rândul {nr}: {g}" for g in greseli)
    if not perioade and not erori:
        raise EroareFisier("fișierul nu are nicio perioadă")
    return perioade, erori


@router.get("/structura/sablon.csv")
def sablon(an: str = Query(...)) -> Response:
    try:
        continut = sablon_csv(an)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return Response(
        continut,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="structura-{an}-sablon.csv"'},
    )


@router.post("/structura/import")
async def importa(
    an: Annotated[str, Form()],
    fisier: Annotated[UploadFile, File()],
    inlocuieste: Annotated[bool, Form()] = False,
    db: Session = Depends(get_db),
) -> dict:
    """Totul sau nimic: la orice rând greșit nu se salvează nimic. `inlocuieste` șterge întâi
    perioadele anului, ca fișierul să devină structura întreagă."""
    try:
        valideaza_an(an)
        perioade, erori = citeste_csv(decodeaza(await fisier.read()), an)
    except (EroareFisier, ValueError) as e:
        raise HTTPException(422, str(e)) from e
    if erori:
        rest = len(erori) - _MAX_ERORI
        raise HTTPException(422, "; ".join(erori[:_MAX_ERORI]) + (f"; și încă {rest}" if rest > 0 else ""))
    if inlocuieste:
        db.execute(delete(StructuraAn).where(StructuraAn.an_univ == an))
    for p in perioade:
        db.add(StructuraAn(
            an_univ=an, fel=p.fel, semestru=p.semestru, nume=p.nume, data_inceput=p.data_inceput,
            data_sfarsit=p.data_sfarsit, saptamana=p.saptamana, pentru=p.pentru,
        ))
    db.commit()
    return {**_structura(db, an), "importate": len(perioade)}


__all__ = ["router", "termene", "valideaza_an"]
