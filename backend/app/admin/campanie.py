"""Acțiunea „Generator de orare”, partea de pregătire a unei campanii: campania nouă (cu
refolosire din campaniile trecute), structura anului (formațiuni) și nomenclatoarele (discipline,
săli, profesori) fără dubluri, planul cu echipele de profesori și disponibilitatea din CSV."""
from __future__ import annotations

import json
import re
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import (
    Activitate, ActivitateGrupa, ActivitateProfesor, CerintaCoprofesor, CerintaGrupa, CerintaPlan, CerintaProfesor, Disponibilitate, DisponibilitateStare, Grupa, Materie,
    Ora, OraGrupa, OraProfesor, Perioada, Profesor, Sala, Setare, User,
)
from ..db.vocabular import CATEGORII_SALA, NIVELURI, NIVELURI_PLAN, SEMIGRUPE, TIPARE, TIPURI_PLAN, TIPURI_SALA
from ..domain.ierarhie import cod_specializare
from ..domain.slug import fara_diacritice, slug_unic, slugify
from ..generator import disponibilitate_csv as dcsv
from ..generator.campanie import PARTI, cheie_setari, creeaza_campanie, surse
from ..generator.date import Ierarhie
from ..generator.plan import expandeaza, repartizeaza_perioada, sterge_activitati, tinte_linie
from ..importuri.csv_orar import EroareFisier, decodeaza
from .generator import CoprofesorIn, coprofesori_json, valideaza_coprofesori

router = APIRouter(prefix="/generator", tags=["admin: campanii"])


def _perioada(db: Session, pid: int) -> Perioada:
    p = db.get(Perioada, pid)
    if p is None:
        raise HTTPException(404, "perioada nu există")
    return p


def _norm(text: str) -> str:
    return " ".join(re.split(r"[^a-z0-9]+", fara_diacritice(text).lower())).strip()


# ---------------------------------------------------------------- campanii


@router.get("/campanii/surse")
def campanii_surse(db: Session = Depends(get_db)) -> dict:
    return {"campanii": surse(db), "parti": list(PARTI)}


class CampanieIn(BaseModel):
    an: str
    semestru: int
    id_sursa: int | None = None
    parti: list[str] = Field(default_factory=list)


@router.post("/campanii")
def campanie_noua(body: CampanieIn, db: Session = Depends(get_db)) -> dict:
    try:
        rap = creeaza_campanie(db, body.an.strip(), body.semestru, body.id_sursa, set(body.parti))
    except ValueError as e:
        db.rollback()
        raise HTTPException(422, str(e)) from e
    db.commit()
    return rap.__dict__


@router.get("/{pid}/setari")
def setari(pid: int, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    s = db.get(Setare, cheie_setari(pid))
    return {"config": json.loads(s.valoare) if s else None}


# ---------------------------------------------------------------- structura anului


def _nod(g: Grupa) -> dict:
    return {
        "id": g.id_grupa, "nume": g.nume, "tip": g.tip, "parinte": g.parinte, "slug": g.slug,
        "specializare": g.specializare, "an_studiu": g.an_studiu, "nr_studenti": g.nr_studenti,
    }


@router.get("/{pid}/structura")
def structura(pid: int, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db, pid)
    noduri = sorted(db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ)), key=lambda g: (g.tip, g.nume))
    return {"an": p.an_univ, "noduri": [_nod(g) for g in noduri]}


def _grupa(db: Session, an: str, nume: str, tip: str, parinte: int | None, slug_baza: str, **extra) -> tuple[Grupa, bool]:
    """Nodul (tip, părinte, nume) al anului, ca la import; îl creează doar dacă lipsește."""
    g = db.scalar(
        select(Grupa).where(
            Grupa.an_universitar == an, Grupa.tip == tip, Grupa.nume == nume,
            Grupa.parinte.is_(None) if parinte is None else Grupa.parinte == parinte,
        )
    )
    if g is not None:
        return g, False
    sluguri = set(db.scalars(select(Grupa.slug).where(Grupa.an_universitar == an)))
    g = Grupa(
        nume=nume[:160], tip=tip, parinte=parinte, an_universitar=an,
        slug=slug_unic(slug_baza, sluguri.__contains__, 180), **extra,
    )
    db.add(g)
    db.flush()
    return g, True


class SerieIn(BaseModel):
    specializare: str = Field(min_length=1, max_length=40)
    #: Numărul seriei, două cifre: prima e anul de studiu („14” = anul 1, seria 4).
    serie: str = Field(pattern=r"^\d{2}$")
    grupe: int = Field(ge=1, le=9)
    semigrupe: int = Field(default=0, ge=0, le=len(SEMIGRUPE))
    #: Studenți pe grupă.
    nr_studenti: int | None = Field(default=None, ge=1, le=2000)


@router.post("/{pid}/structura/serie")
def serie_noua(pid: int, body: SerieIn, db: Session = Depends(get_db)) -> dict:
    """O serie cu N grupe (și M semigrupe fiecare), cu numele din orar: specializarea, „Seria 14”,
    „Grupa 141”, „Grupa 141 Gr_1”. Un import CSV ulterior le recunoaște."""
    p = _perioada(db, pid)
    spec = cod_specializare(body.specializare)
    an_st = int(body.serie[0])
    create = 0
    sp, nou = _grupa(db, p.an_univ, spec, "specializare", None, spec, specializare=spec)
    create += nou
    se, nou = _grupa(
        db, p.an_univ, f"Seria {body.serie}", "serie", sp.id_grupa, f"seria {body.serie}", specializare=spec, an_studiu=an_st
    )
    create += nou
    pe_sg = -(-body.nr_studenti // body.semigrupe) if body.nr_studenti and body.semigrupe else None
    for i in range(1, body.grupe + 1):
        nr = f"{body.serie}{i}"
        gr, nou = _grupa(
            db, p.an_univ, f"Grupa {nr}", "grupa", se.id_grupa, f"grupa {nr}", specializare=spec, an_studiu=an_st,
            nr_studenti=None if body.semigrupe else body.nr_studenti,
        )
        create += nou
        for sg in SEMIGRUPE[: body.semigrupe]:
            _, nou = _grupa(
                db, p.an_univ, f"Grupa {nr} {sg}", "semigrupa", gr.id_grupa, f"grupa {nr} {sg}",
                specializare=spec, an_studiu=an_st, nr_studenti=pe_sg,
            )
            create += nou
    db.commit()
    return {"create": create, "id_serie": se.id_grupa}


class NodIn(BaseModel):
    nume: str = Field(min_length=1, max_length=160)
    tip: str
    parinte: int | None = None
    nr_studenti: int | None = Field(default=None, ge=1, le=2000)


@router.post("/{pid}/structura/noduri")
def nod_nou(pid: int, body: NodIn, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db, pid)
    if body.tip not in NIVELURI:
        raise HTTPException(422, f"tipul trebuie să fie unul din {', '.join(NIVELURI)}")
    par = None
    if body.parinte is not None:
        par = db.get(Grupa, body.parinte)
        if par is None or par.an_universitar != p.an_univ:
            raise HTTPException(422, "părintele nu e în anul campaniei")
        if par.tip in ("optional", "semigrupa"):
            raise HTTPException(422, "pachetele și semigrupele nu au formațiuni sub ele")
    nume = " ".join(body.nume.split())
    g, nou = _grupa(
        db, p.an_univ, nume, body.tip, body.parinte, nume,
        specializare=par.specializare if par else (cod_specializare(nume) if body.tip == "specializare" else None),
        an_studiu=par.an_studiu if par else None, nr_studenti=body.nr_studenti,
    )
    db.commit()
    return {**_nod(g), "existent": not nou}


class NodModificat(BaseModel):
    nume: str | None = Field(default=None, min_length=1, max_length=160)
    nr_studenti: int | None = Field(default=None, ge=1, le=2000)


@router.put("/structura/noduri/{gid}")
def modifica_nod(gid: int, body: NodModificat, db: Session = Depends(get_db)) -> dict:
    g = db.get(Grupa, gid)
    if g is None:
        raise HTTPException(404, "formațiunea nu există")
    date = body.model_dump(exclude_unset=True)
    if date.get("nume"):
        g.nume = " ".join(date["nume"].split())
    if "nr_studenti" in date:
        g.nr_studenti = date["nr_studenti"]
    db.commit()
    return _nod(g)


def _folosiri_nod(db: Session, gid: int) -> int:
    return sum(
        db.scalar(select(func.count()).select_from(model).where(col == gid)) or 0
        for model, col in (
            (Ora, Ora.id_grupa), (OraGrupa, OraGrupa.id_grupa), (Activitate, Activitate.id_grupa),
            (ActivitateGrupa, ActivitateGrupa.id_grupa), (CerintaPlan, CerintaPlan.id_formatiune),
            (CerintaGrupa, CerintaGrupa.id_grupa),
            (User, User.id_grupa), (Grupa, Grupa.parinte),
        )
    )


@router.delete("/structura/noduri/{gid}")
def sterge_nod(gid: int, db: Session = Depends(get_db)) -> dict:
    g = db.get(Grupa, gid)
    if g is None:
        raise HTTPException(404, "formațiunea nu există")
    if _folosiri_nod(db, gid):
        raise HTTPException(409, f"{g.nume} e folosită (ore, cerințe, plan, conturi sau formațiuni sub ea)")
    db.delete(g)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- nomenclatoare (fără dubluri)

MODELE = {"materii": Materie, "sali": Sala, "profesori": Profesor}


def _model(fel: str):  # noqa: ANN202
    if fel not in MODELE:
        raise HTTPException(404, "nomenclator necunoscut")
    return MODELE[fel]


def _rand(fel: str, x) -> dict:  # noqa: ANN001
    if fel == "materii":
        return {"id": x.id_materie, "nume": x.nume, "detaliu": x.denumire}
    if fel == "sali":
        return {"id": x.id_sala, "nume": x.nume, "detaliu": x.categorie or x.tip}
    return {"id": x.id_profesor, "nume": x.nume, "detaliu": x.titlu}


@router.get("/nomenclator/{fel}")
def nomenclator(fel: str, q: str = Query(default="", max_length=80), db: Session = Depends(get_db)) -> list[dict]:
    m = _model(fel)
    rows = list(db.scalars(select(m).order_by(m.nume)))
    if q.strip():
        cautat = _norm(q)
        if fel == "profesori":
            ids = set(dcsv.potriveste(q, [(r.id_profesor, r.nume) for r in rows]))
            # întâi potrivirile de nume (cu inițiale, în orice ordine), apoi cele parțiale
            rows = sorted(
                (r for r in rows if r.id_profesor in ids or cautat in _norm(r.nume)), key=lambda r: r.id_profesor not in ids
            )
        else:
            rows = [
                r for r in rows
                if cautat in _norm(r.nume) or (fel == "materii" and r.denumire and cautat in _norm(r.denumire))
            ]
    return [_rand(fel, r) for r in rows[:300]]


class NomenclatorIn(BaseModel):
    nume: str = Field(min_length=1, max_length=120)
    denumire: str | None = Field(default=None, max_length=200)
    titlu: str | None = Field(default=None, max_length=40)
    categorie: str | None = None
    nr_locuri: int | None = Field(default=None, ge=1, le=2000)
    tip: str = "fizica"


@router.post("/nomenclator/{fel}")
def nomenclator_nou(fel: str, body: NomenclatorIn, db: Session = Depends(get_db)) -> dict:
    """Creează doar dacă nu există deja (același slug sau nume normalizat; la profesori, aceleași
    nume în orice ordine); altfel întoarce elementul existent, cu `existent: true`."""
    m = _model(fel)
    nume = " ".join(body.nume.split())
    rows = list(db.scalars(select(m)))
    if fel == "profesori":
        dubluri = [r for r in rows if sorted(dcsv.tokeni(r.nume)) == sorted(dcsv.tokeni(nume))]
    else:
        dubluri = [r for r in rows if r.slug == slugify(nume)[:180] or _norm(r.nume) == _norm(nume)]
    if dubluri:
        return {**_rand(fel, dubluri[0]), "existent": True}
    sluguri = {r.slug for r in rows}
    if fel == "materii":
        x = Materie(nume=nume[:160], slug=slug_unic(nume, sluguri.__contains__, 180), denumire=body.denumire)
    elif fel == "sali":
        if body.tip not in TIPURI_SALA:
            raise HTTPException(422, "tip de sală necunoscut")
        if body.categorie not in (None, *CATEGORII_SALA):
            raise HTTPException(422, "categorie necunoscută")
        x = Sala(
            nume=nume[:80], slug=slug_unic(nume, sluguri.__contains__, 90), tip=body.tip, blocata=False,
            categorie=body.categorie, nr_locuri=body.nr_locuri,
        )
    else:
        x = Profesor(nume=nume, slug=slug_unic(nume, sluguri.__contains__, 140), titlu=body.titlu)
    db.add(x)
    db.commit()
    return {**_rand(fel, x), "existent": False}


@router.delete("/nomenclator/{fel}/{xid}")
def nomenclator_sterge(fel: str, xid: int, db: Session = Depends(get_db)) -> dict:
    x = db.get(_model(fel), xid)
    if x is None:
        raise HTTPException(404, "nu există")
    folosiri = {
        "materii": ((Ora, Ora.id_materie), (Activitate, Activitate.id_materie), (CerintaPlan, CerintaPlan.id_materie)),
        "sali": ((Ora, Ora.id_sala), (Activitate, Activitate.id_sala_fixa), (CerintaPlan, CerintaPlan.id_sala_fixa)),
        "profesori": (
            (Ora, Ora.id_profesor), (Activitate, Activitate.id_profesor), (CerintaPlan, CerintaPlan.id_profesor),
            (CerintaProfesor, CerintaProfesor.id_profesor), (OraProfesor, OraProfesor.id_profesor),
            (ActivitateProfesor, ActivitateProfesor.id_profesor), (CerintaCoprofesor, CerintaCoprofesor.id_profesor),
        ),
    }[fel]
    if any(db.scalar(select(func.count()).select_from(mm).where(col == xid)) for mm, col in folosiri):
        raise HTTPException(409, f"{x.nume} e folosit în orar, cerințe sau plan")
    db.delete(x)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- planul


class MembruEchipa(BaseModel):
    id_profesor: int
    max_ore: int | None = Field(default=None, ge=1, le=60)


class LinieIn(BaseModel):
    id_materie: int
    id_formatiune: int
    tip: str
    nivel: str = "formatiune"
    durata: int = Field(default=2, ge=1, le=6)
    tipar: str = "saptamanal"
    saptamani: str | None = Field(default=None, max_length=80)
    categorie_sala: str | None = None
    id_sala_fixa: int | None = None
    id_profesor: int | None = None
    echipa: list[MembruEchipa] = Field(default_factory=list)
    #: Formațiunile care mai participă (curs comun mai multor serii, țintele unui pachet).
    legate: list[int] = Field(default_factory=list)
    #: Alți profesori lângă titular („A / B”, „1-7 A, 8-14 B”); doar la liniile cu titular.
    coprofesori: list[CoprofesorIn] = Field(default_factory=list)


def _valideaza_linie(db: Session, p: Perioada, body: LinieIn) -> None:
    if body.tip not in TIPURI_PLAN:
        raise HTTPException(422, f"tipul trebuie să fie unul din {', '.join(TIPURI_PLAN)}")
    if body.nivel not in NIVELURI_PLAN:
        raise HTTPException(422, f"nivelul trebuie să fie unul din {', '.join(NIVELURI_PLAN)}")
    if body.tipar not in TIPARE:
        raise HTTPException(422, f"tiparul trebuie să fie unul din {', '.join(TIPARE)}")
    if body.categorie_sala not in (None, *CATEGORII_SALA):
        raise HTTPException(422, "categorie de sală necunoscută")
    if db.get(Materie, body.id_materie) is None:
        raise HTTPException(422, "disciplina nu există")
    g = db.get(Grupa, body.id_formatiune)
    if g is None or g.an_universitar != p.an_univ:
        raise HTTPException(422, "formațiunea nu e în anul campaniei")
    if body.id_sala_fixa is not None and db.get(Sala, body.id_sala_fixa) is None:
        raise HTTPException(422, "sala nu există")
    if body.legate:
        ani = set(db.scalars(select(Grupa.an_universitar).where(Grupa.id_grupa.in_(body.legate))))
        if db.scalar(select(func.count()).select_from(Grupa).where(Grupa.id_grupa.in_(body.legate))) != len(set(body.legate)) or ani != {p.an_univ}:
            raise HTTPException(422, "formațiunile legate trebuie să fie din anul campaniei")
    profi = {m.id_profesor for m in body.echipa} | ({body.id_profesor} if body.id_profesor else set())
    if profi and db.scalar(select(func.count()).select_from(Profesor).where(Profesor.id_profesor.in_(profi))) != len(profi):
        raise HTTPException(422, "un profesor nu există")
    if body.id_profesor is None and not body.echipa:
        raise HTTPException(422, "alege un titular sau o echipă de profesori")
    valideaza_coprofesori(db, body.coprofesori, body.id_profesor)


def _scrie_linie(db: Session, c: CerintaPlan, body: LinieIn) -> None:
    for k in ("id_materie", "id_formatiune", "tip", "nivel", "durata", "tipar", "categorie_sala", "id_sala_fixa", "id_profesor"):
        setattr(c, k, getattr(body, k))
    c.saptamani = (body.saptamani or "").strip() or None
    db.flush()
    db.execute(delete(CerintaProfesor).where(CerintaProfesor.id_cerinta == c.id))
    echipa = {m.id_profesor: m.max_ore for m in body.echipa}
    db.add_all(CerintaProfesor(id_cerinta=c.id, id_profesor=pr, max_ore=mo) for pr, mo in sorted(echipa.items()))
    db.execute(delete(CerintaGrupa).where(CerintaGrupa.id_cerinta == c.id))
    db.add_all(CerintaGrupa(id_cerinta=c.id, id_grupa=g) for g in sorted(set(body.legate) - {c.id_formatiune}))
    db.execute(delete(CerintaCoprofesor).where(CerintaCoprofesor.id_cerinta == c.id))
    db.add_all(
        CerintaCoprofesor(id_cerinta=c.id, id_profesor=x, saptamani=sapt)
        for x, sapt in valideaza_coprofesori(db, body.coprofesori, body.id_profesor)
    )
    db.flush()


@router.get("/{pid}/plan")
def plan(pid: int, db: Session = Depends(get_db)) -> list[dict]:
    p = _perioada(db, pid)
    ier = Ierarhie.a_anului(db, p.an_univ)
    linii = list(db.scalars(select(CerintaPlan).where(CerintaPlan.id_perioada == pid).order_by(CerintaPlan.id)))
    ids = [c.id for c in linii] or [-1]
    materii = {m.id_materie: m.nume for m in db.scalars(select(Materie))}
    profi = {x.id_profesor: x.nume for x in db.scalars(select(Profesor))}
    sali = {s.id_sala: s.nume for s in db.scalars(select(Sala))}
    echipe: dict[int, list[dict]] = {}
    for cp in db.scalars(select(CerintaProfesor).where(CerintaProfesor.id_cerinta.in_(ids))):
        echipe.setdefault(cp.id_cerinta, []).append(
            {"id_profesor": cp.id_profesor, "nume": profi.get(cp.id_profesor, "?"), "max_ore": cp.max_ore}
        )
    legate: dict[int, list[dict]] = {}
    for cg in db.scalars(select(CerintaGrupa).where(CerintaGrupa.id_cerinta.in_(ids))):
        if cg.id_grupa in ier.noduri:
            legate.setdefault(cg.id_cerinta, []).append({"id": cg.id_grupa, "nume": ier.noduri[cg.id_grupa].nume})
    coprofi = coprofesori_json(db, CerintaCoprofesor, CerintaCoprofesor.id_cerinta, ids)
    acts: dict[int, list[dict]] = {}
    for a in db.scalars(select(Activitate).where(Activitate.id_cerinta.in_(ids)).order_by(Activitate.id_activitate)):
        g = ier.noduri.get(a.id_grupa)
        acts.setdefault(a.id_cerinta, []).append({
            "id": a.id_activitate,
            "formatiune": (g.nume if g else "?") + (f" {a.semigrupa}" if a.semigrupa else ""),
            "id_profesor": a.id_profesor, "profesor": profi.get(a.id_profesor), "fixat": a.profesor_fixat,
        })

    def nod(i: int) -> Grupa | None:
        return ier.noduri.get(i)

    return [
        {
            "id": c.id, "id_materie": c.id_materie, "materie": materii.get(c.id_materie, "?"),
            "id_formatiune": c.id_formatiune,
            "formatiune": nod(c.id_formatiune).nume if nod(c.id_formatiune) else "?",
            "tip_formatiune": nod(c.id_formatiune).tip if nod(c.id_formatiune) else None,
            "tip": c.tip, "nivel": c.nivel, "durata": c.durata, "tipar": c.tipar, "saptamani": c.saptamani,
            "categorie_sala": c.categorie_sala, "id_sala_fixa": c.id_sala_fixa, "sala_fixa": sali.get(c.id_sala_fixa),
            "id_profesor": c.id_profesor, "profesor": profi.get(c.id_profesor),
            "coprofesori": coprofi.get(c.id, []),
            "echipa": sorted(echipe.get(c.id, []), key=lambda e: e["nume"]),
            "legate": sorted(legate.get(c.id, []), key=lambda g: g["nume"]),
            "tinte": len(tinte_linie(ier, c)),
            "activitati": acts.get(c.id, []),
        }
        for c in linii
    ]


@router.post("/{pid}/plan")
def linie_noua(pid: int, body: LinieIn, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db, pid)
    _valideaza_linie(db, p, body)
    c = CerintaPlan(id_perioada=pid)
    db.add(c)
    _scrie_linie(db, c, body)
    db.commit()
    return {"id": c.id}


@router.put("/plan/{lid}")
def modifica_linie(lid: int, body: LinieIn, db: Session = Depends(get_db)) -> dict:
    c = db.get(CerintaPlan, lid)
    if c is None:
        raise HTTPException(404, "linia nu există")
    _valideaza_linie(db, _perioada(db, c.id_perioada), body)
    _scrie_linie(db, c, body)
    db.commit()
    return {"id": c.id}


@router.delete("/plan/{lid}")
def sterge_linie(lid: int, db: Session = Depends(get_db)) -> dict:
    c = db.get(CerintaPlan, lid)
    if c is None:
        raise HTTPException(404, "linia nu există")
    ids = list(db.scalars(select(Activitate.id_activitate).where(Activitate.id_cerinta == lid)))
    if ids:
        sterge_activitati(db, ids)
    db.execute(delete(CerintaProfesor).where(CerintaProfesor.id_cerinta == lid))
    db.execute(delete(CerintaCoprofesor).where(CerintaCoprofesor.id_cerinta == lid))
    db.execute(delete(CerintaGrupa).where(CerintaGrupa.id_cerinta == lid))
    db.delete(c)
    db.commit()
    return {"activitati_sterse": len(ids)}


@router.post("/{pid}/plan/expandeaza")
def plan_expandeaza(pid: int, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    rez = expandeaza(db, pid)
    db.commit()
    return rez.ca_dict()


class RepartizareIn(BaseModel):
    doar_goale: bool = True


@router.post("/{pid}/plan/repartizeaza")
def plan_repartizeaza(pid: int, body: RepartizareIn, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    exp = expandeaza(db, pid)
    rez = repartizeaza_perioada(db, pid, body.doar_goale)
    db.commit()
    return {**rez, "expandare": exp.ca_dict()}


# ---------------------------------------------------------------- disponibilitatea din CSV


@router.get("/disponibilitate/sablon")
def sablon_disponibilitate() -> Response:
    return Response(
        dcsv.SABLON,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="disponibilitate-sablon.csv"'},
    )


async def _plan_csv(db: Session, pid: int, fisier: UploadFile, suprascrie: bool) -> dcsv.PlanDisp:
    _perioada(db, pid)
    try:
        return dcsv.planifica(db, pid, decodeaza(await fisier.read()), suprascrie)
    except EroareFisier as e:
        raise HTTPException(422, str(e)) from e


@router.post("/{pid}/disponibilitate/csv/previzualizare")
async def disponibilitate_previzualizare(
    pid: int,
    fisier: Annotated[UploadFile, File()],
    suprascrie: Annotated[bool, Form()] = False,
    db: Session = Depends(get_db),
) -> dict:
    return dcsv.rezumat(db, await _plan_csv(db, pid, fisier, suprascrie))


@router.post("/{pid}/disponibilitate/csv/aplica")
async def disponibilitate_aplica(
    pid: int,
    fisier: Annotated[UploadFile, File()],
    suprascrie: Annotated[bool, Form()] = False,
    db: Session = Depends(get_db),
) -> dict:
    plan_ = await _plan_csv(db, pid, fisier, suprascrie)
    try:
        rez = dcsv.aplica(db, pid, plan_)
    except ValueError as e:
        db.rollback()
        raise HTTPException(422, str(e)) from e
    db.commit()
    return {**rez, "necunoscuti": len(plan_.necunoscuti), "ambigui": len(plan_.ambigui)}


@router.get("/{pid}/disponibilitate/stare")
def disponibilitate_stare(pid: int, db: Session = Depends(get_db)) -> dict:
    """Cine are disponibilitatea completată (și de unde) dintre profesorii campaniei."""
    _perioada(db, pid)
    implicati = set(
        db.scalars(select(Activitate.id_profesor).where(Activitate.id_perioada == pid, Activitate.id_profesor.isnot(None)))
    )
    linii = select(CerintaPlan.id).where(CerintaPlan.id_perioada == pid)
    implicati |= set(db.scalars(select(CerintaProfesor.id_profesor).where(CerintaProfesor.id_cerinta.in_(linii))))
    implicati |= set(
        db.scalars(select(CerintaPlan.id_profesor).where(CerintaPlan.id_perioada == pid, CerintaPlan.id_profesor.isnot(None)))
    )
    stari = {
        s.id_profesor: s for s in db.scalars(select(DisponibilitateStare).where(DisponibilitateStare.id_perioada == pid))
    }
    cu_ore = set(db.scalars(select(Disponibilitate.id_profesor).where(Disponibilitate.id_perioada == pid)))
    toti = implicati | set(stari) | cu_ore
    rows = []
    for x in db.scalars(select(Profesor).where(Profesor.id_profesor.in_(toti or {-1})).order_by(Profesor.nume)):
        s = stari.get(x.id_profesor)
        rows.append({
            "id": x.id_profesor, "nume": x.nume, "implicat": x.id_profesor in implicati,
            "sursa": s.sursa if s else ("admin" if x.id_profesor in cu_ore else None),
            "completata_la": s.completata_la.isoformat() if s else None,
        })
    return {
        "profesori": rows,
        "completati": sum(1 for r in rows if r["sursa"] and r["implicat"]),
        "lipsa": sum(1 for r in rows if not r["sursa"] and r["implicat"]),
    }
