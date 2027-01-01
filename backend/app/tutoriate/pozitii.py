"""Pozițiile deschise ale campaniei, alese din orarul semestrului (#22)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, Materie, PozitieTutoriat
from ..domain.tutoriate import (
    are_tutoriate, max_tutoriate, poate_fi_alocat, serii_lista, serii_text, verifica_pozitia,
)
from . import schema as s
from .campanie import campania
from .orar import materii_din_orar

router = APIRouter()

#: Pozițiile se schimbă doar până la publicare.
STARI_EDITABILE = ("draft", "recrutare_deschisa", "selectie_si_planificare")


def nr_tutori(db: Session, id_pozitie: int) -> int:
    """Candidații poziției: aplicanți acceptați care au ales-o și pot fi alocați pe ea."""
    rows = db.execute(
        select(AplicatieMaterie.eligibil, AplicatieMaterie.fortat, AplicatieMaterie.stare_derogare)
        .join(AplicatieTutoriat, AplicatieTutoriat.id_aplicatie == AplicatieMaterie.id_aplicatie)
        .where(AplicatieMaterie.id_pozitie == id_pozitie, AplicatieTutoriat.stare == "acceptat",
               or_(AplicatieMaterie.decizie.is_(None), AplicatieMaterie.decizie != "respins"))
    )
    return sum(1 for el, fo, de in rows if poate_fi_alocat(bool(el), bool(fo), de))


def descrie_pozitie(db: Session, p: PozitieTutoriat, c: CampanieTutoriate) -> s.Pozitie:
    m = db.get(Materie, p.id_materie)
    return s.Pozitie(
        id=p.id_pozitie, id_materie=p.id_materie, materie=m.nume if m else "?", specializare=p.specializare,
        an_studiu=p.an_studiu, serii=serii_lista(p.serii), nr_tutoriate=p.nr_tutoriate,
        nr_tutori=nr_tutori(db, p.id_pozitie), max_tutoriate=max_tutoriate(p.specializare),
        motiv_peste_limita=p.motiv_peste_limita,
    )


def _editabila(c: CampanieTutoriate) -> None:
    if c.stare not in STARI_EDITABILE:
        raise HTTPException(422, "pozițiile nu se mai schimbă după publicare")


def _pozitia(db: Session, id_pozitie: int) -> tuple[PozitieTutoriat, CampanieTutoriate]:
    p = db.get(PozitieTutoriat, id_pozitie)
    if p is None:
        raise HTTPException(404, "poziția nu există")
    return p, db.get(CampanieTutoriate, p.id_campanie)


@router.get("/campanie/{id_campanie}/materii", response_model=s.MateriiOrar)
def materiile_din_orar(id_campanie: int, db: Session = Depends(get_db)) -> s.MateriiOrar:
    c = campania(db, id_campanie)
    deschise = {
        (p.id_materie, p.specializare, p.an_studiu): p.id_pozitie
        for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))
    }
    return s.MateriiOrar(materii=[
        s.MaterieOrar(
            id_materie=m.id_materie, materie=m.materie, specializare=m.specializare, an_studiu=m.an_studiu,
            serii=serii_lista(serii_text(list(m.serii))),
            id_pozitie=deschise.get((m.id_materie, m.specializare, m.an_studiu)),
            max_tutoriate=max_tutoriate(m.specializare),
        )
        for m in materii_din_orar(db, c) if are_tutoriate(m.an_studiu, m.specializare)
    ])


@router.get("/campanie/{id_campanie}/pozitii", response_model=s.Pozitii)
def pozitiile(id_campanie: int, db: Session = Depends(get_db)) -> s.Pozitii:
    c = campania(db, id_campanie)
    lista = db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))
    descrise = [descrie_pozitie(db, p, c) for p in lista]
    return s.Pozitii(pozitii=sorted(descrise, key=lambda p: (p.specializare, p.an_studiu, p.materie.lower())))


@router.post("/campanie/{id_campanie}/pozitii", response_model=s.Pozitie)
def pozitie_noua(id_campanie: int, body: s.PozitieNoua, db: Session = Depends(get_db)) -> s.Pozitie:
    c = campania(db, id_campanie)
    _editabila(c)
    nr = body.nr_tutoriate or max_tutoriate(body.specializare)
    if motiv := verifica_pozitia(body.specializare, body.an_studiu, nr):
        raise HTTPException(422, motiv)
    din_orar = next(
        (m for m in materii_din_orar(db, c)
         if (m.id_materie, m.specializare, m.an_studiu) == (body.id_materie, body.specializare, body.an_studiu)),
        None,
    )
    if din_orar is None:
        raise HTTPException(422, "materia nu e în orarul semestrului pentru specializarea și anul alese")
    duplicat = db.scalar(select(PozitieTutoriat.id_pozitie).where(
        PozitieTutoriat.id_campanie == c.id_campanie, PozitieTutoriat.id_materie == body.id_materie,
        PozitieTutoriat.specializare == body.specializare, PozitieTutoriat.an_studiu == body.an_studiu,
    ))
    if duplicat is not None:
        raise HTTPException(409, "există deja o poziție pentru materia, specializarea și anul alese")
    serii = set(body.serii) or din_orar.serii
    if not serii <= din_orar.serii:
        raise HTTPException(422, f"seriile țintă trebuie să aibă materia: {', '.join(sorted(din_orar.serii))}")
    p = PozitieTutoriat(
        id_campanie=c.id_campanie, id_materie=body.id_materie, specializare=body.specializare,
        an_studiu=body.an_studiu, serii=serii_text(list(serii)), nr_tutoriate=nr,
    )
    db.add(p)
    db.commit()
    return descrie_pozitie(db, p, c)


@router.post("/campanie/{id_campanie}/pozitii/toate", response_model=s.PozitiiDeschise)
def deschide_la_toate(id_campanie: int, db: Session = Depends(get_db)) -> s.PozitiiDeschise:
    """Câte o poziție (un tutoriat, toate seriile care au materia) la fiecare materie din orar
    care nu are încă una (#53); pozițiile deja deschise rămân cum sunt."""
    c = campania(db, id_campanie)
    _editabila(c)
    existente = {
        (p.id_materie, p.specializare, p.an_studiu)
        for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))
    }
    noi = [
        PozitieTutoriat(
            id_campanie=c.id_campanie, id_materie=m.id_materie, specializare=m.specializare,
            an_studiu=m.an_studiu, serii=serii_text(list(m.serii)), nr_tutoriate=1,
        )
        for m in materii_din_orar(db, c)
        if are_tutoriate(m.an_studiu, m.specializare)
        and (m.id_materie, m.specializare, m.an_studiu) not in existente
    ]
    db.add_all(noi)
    db.commit()
    return s.PozitiiDeschise(deschise=len(noi), pozitii=pozitiile(id_campanie, db).pozitii)


@router.put("/pozitii/{id_pozitie}", response_model=s.Pozitie)
def modifica_pozitia(id_pozitie: int, body: s.PozitieModificare, db: Session = Depends(get_db)) -> s.Pozitie:
    p, c = _pozitia(db, id_pozitie)
    _editabila(c)
    campuri = body.model_fields_set
    if "serii" in campuri and body.serii is not None:
        if not body.serii:
            raise HTTPException(422, "alege cel puțin o serie țintă")
        p.serii = serii_text(body.serii)
    if "nr_tutoriate" in campuri and body.nr_tutoriate is not None:
        peste = body.nr_tutoriate > max_tutoriate(p.specializare)
        justificare = " ".join((body.motiv_peste_limita or p.motiv_peste_limita or "").split()) if peste else None
        if motiv := verifica_pozitia(p.specializare, p.an_studiu, body.nr_tutoriate, justificare):
            raise HTTPException(422, motiv)
        p.nr_tutoriate, p.motiv_peste_limita = body.nr_tutoriate, justificare or None
    db.commit()
    return descrie_pozitie(db, p, c)


@router.delete("/pozitii/{id_pozitie}")
def sterge_pozitia(id_pozitie: int, db: Session = Depends(get_db)) -> dict:
    p, c = _pozitia(db, id_pozitie)
    _editabila(c)
    db.delete(p)
    db.commit()
    return {"ok": True}
