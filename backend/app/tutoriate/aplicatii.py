"""Aplicațiile tutorilor, pentru responsabili (#27): lista cu filtre și detaliile.
Datele personale (nume, email, răspunsuri) se văd doar cu permisiunea `tutoriate` (garda
routerului de admin)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, Grupa, User
from ..domain.tutoriate import (
    STARI_EVALUARE, TranzitieRefuzata, ore_practica_maxime, poate_fi_alocat, tranzitie_aplicatie,
)
from . import schema as s
from .aplicare import _materii, contact, disponibilitate, raspunsuri
from .campanie import campania
from .certificat import certificatul, descarca
from .formular import intrebari_campaniei

router = APIRouter()

PE_PAGINA = 50


def _rezumat(db: Session, a: AplicatieTutoriat, u: User, g: Grupa | None) -> dict:
    numar = dict(db.execute(
        select(AplicatieDisponibilitate.stare, func.count()).where(AplicatieDisponibilitate.id_aplicatie == a.id_aplicatie)
        .group_by(AplicatieDisponibilitate.stare)
    ).all())
    return dict(
        id=a.id_aplicatie, nume=u.nume, email=u.email, grupa=g.nume if g else None, an_studiu=g.an_studiu if g else None,
        stare=a.stare, eligibil=a.eligibil, derogare_ceruta=a.derogare_ceruta, materii=_materii(db, a),
        nr_nu_pot=numar.get("nu_pot", 0), nr_nu_prefer=numar.get("nu_prefer", 0), modificat_la=a.modificat_la,
    )


def descrie_detaliu(db: Session, a: AplicatieTutoriat) -> s.AplicatieDetaliu:
    u = db.get(User, a.id_user)
    id_grupa = a.id_grupa or (u.id_grupa if u else None)
    g = db.get(Grupa, id_grupa) if id_grupa else None
    primite = raspunsuri(a)
    afisate = [
        s.RaspunsAfisat(intrebare=q.text, raspuns=primite[str(q.id_intrebare)])
        for q in intrebari_campaniei(db, a.id_campanie) if str(q.id_intrebare) in primite
    ]
    return s.AplicatieDetaliu(**_rezumat(db, a, u, g), raspunsuri=afisate, disponibilitate=disponibilitate(db, a), nota=a.nota,
                              punctaj=a.punctaj,
                              ore_practica_maxime=ore_practica_maxime(g.specializare if g else None, g.an_studiu if g else None),
                              **contact(db, a))


def aplicatia(db: Session, id_aplicatie: int) -> AplicatieTutoriat:
    a = db.get(AplicatieTutoriat, id_aplicatie)
    if a is None:
        raise HTTPException(404, "aplicația nu există")
    return a


@router.get("/campanie/{id_campanie}/aplicatii", response_model=s.PaginaAplicatii)
def aplicatiile(
    id_campanie: int,
    db: Session = Depends(get_db),
    pozitie: int | None = None,
    stare: s.StareAplicatie | None = None,
    eligibil: Literal["da", "nu", "derogare"] | None = None,
    q: str = Query(default="", max_length=80),
    pagina: int = Query(default=1, ge=1),
    pe_pagina: int = Query(default=PE_PAGINA, ge=1, le=100),
) -> s.PaginaAplicatii:
    c = campania(db, id_campanie)
    cerere = (
        select(AplicatieTutoriat, User, Grupa)
        .join(User, User.id == AplicatieTutoriat.id_user)
        .outerjoin(Grupa, Grupa.id_grupa == func.coalesce(AplicatieTutoriat.id_grupa, User.id_grupa))
        .where(AplicatieTutoriat.id_campanie == c.id_campanie)
    )
    if pozitie is not None:
        cerere = cerere.where(AplicatieTutoriat.id_aplicatie.in_(
            select(AplicatieMaterie.id_aplicatie).where(AplicatieMaterie.id_pozitie == pozitie)
        ))
    if stare is not None:
        cerere = cerere.where(AplicatieTutoriat.stare == stare)
    if eligibil == "da":
        cerere = cerere.where(AplicatieTutoriat.eligibil.is_(True))
    elif eligibil == "nu":
        cerere = cerere.where(AplicatieTutoriat.eligibil.is_(False))
    elif eligibil == "derogare":
        cerere = cerere.where(AplicatieTutoriat.derogare_ceruta.is_(True))
    if q.strip():
        tipar = f"%{q.strip().lower()}%"
        cerere = cerere.where(or_(func.lower(User.nume).like(tipar), func.lower(func.coalesce(User.email, "")).like(tipar)))
    total = db.scalar(select(func.count()).select_from(cerere.subquery())) or 0
    randuri = db.execute(
        cerere.order_by(AplicatieTutoriat.modificat_la.desc(), AplicatieTutoriat.id_aplicatie.desc())
        .offset((pagina - 1) * pe_pagina).limit(pe_pagina)
    ).all()
    return s.PaginaAplicatii(
        aplicatii=[s.AplicatieRezumat(**_rezumat(db, a, u, g)) for a, u, g in randuri],
        total=total, pagina=pagina, pe_pagina=pe_pagina,
    )


@router.get("/aplicatii/{id_aplicatie}", response_model=s.AplicatieDetaliu)
def aplicatia_detaliu(id_aplicatie: int, db: Session = Depends(get_db)) -> s.AplicatieDetaliu:
    return descrie_detaliu(db, aplicatia(db, id_aplicatie))


@router.get("/aplicatii/{id_aplicatie}/certificat")
def certificatul_aplicatiei(id_aplicatie: int, db: Session = Depends(get_db)) -> Response:
    """Certificatul de limbă engleză al aplicantului, ca atașament."""
    a = aplicatia(db, id_aplicatie)
    cert = certificatul(db, a.id_campanie, a.id_user)
    if cert is None:
        raise HTTPException(404, "aplicantul n-a încărcat un certificat")
    return descarca(cert)


def _evaluabila(db: Session, a: AplicatieTutoriat) -> None:
    c = db.get(CampanieTutoriate, a.id_campanie)
    if c.stare not in STARI_EVALUARE:
        raise HTTPException(422, "aplicațiile se evaluează doar în recrutare sau în selecție")


def _materia(db: Session, a: AplicatieTutoriat, id_pozitie: int) -> AplicatieMaterie:
    m = db.get(AplicatieMaterie, (a.id_aplicatie, id_pozitie))
    if m is None:
        raise HTTPException(404, "aplicația nu conține această materie")
    return m


def _recalculeaza(db: Session, a: AplicatieTutoriat) -> None:
    materii = list(db.scalars(select(AplicatieMaterie).where(AplicatieMaterie.id_aplicatie == a.id_aplicatie)))
    a.eligibil = all(m.eligibil or m.fortat for m in materii)
    a.derogare_ceruta = any(m.stare_derogare is not None for m in materii)


@router.put("/aplicatii/{id_aplicatie}", response_model=s.AplicatieDetaliu)
def evalueaza(id_aplicatie: int, body: s.Evaluare, db: Session = Depends(get_db)) -> s.AplicatieDetaliu:
    a = aplicatia(db, id_aplicatie)
    _evaluabila(db, a)
    if body.stare is not None:
        try:
            a.stare = tranzitie_aplicatie(a.stare, body.stare)
        except TranzitieRefuzata as e:
            raise HTTPException(422, str(e)) from e
        if a.stare != "acceptat":
            db.execute(update(AplicatieMaterie).where(AplicatieMaterie.id_aplicatie == a.id_aplicatie).values(alocat=False))
    if "nota" in body.model_fields_set:
        a.nota = (body.nota or "").strip() or None
    db.commit()
    return descrie_detaliu(db, a)


@router.put("/aplicatii/{id_aplicatie}/materii/{id_pozitie}", response_model=s.AplicatieDetaliu)
def decide_derogarea(id_aplicatie: int, id_pozitie: int, body: s.DecizieDerogare, db: Session = Depends(get_db)) -> s.AplicatieDetaliu:
    a = aplicatia(db, id_aplicatie)
    _evaluabila(db, a)
    m = _materia(db, a, id_pozitie)
    if body.decizie is not None:
        # acceptat la o materie = acceptat ca tutore (#50); respins la ea nu mai e repartizat acolo
        if body.decizie == "acceptat" and a.stare != "acceptat":
            try:
                a.stare = tranzitie_aplicatie(a.stare, "acceptat")
            except TranzitieRefuzata as e:
                raise HTTPException(422, str(e)) from e
        m.decizie = body.decizie
        if body.decizie == "respins":
            m.alocat = False
    if body.stare is not None:
        if m.stare_derogare is None:
            raise HTTPException(422, "pentru această materie nu s-a cerut o derogare")
        m.stare_derogare = body.stare
    if body.fortat is not None:
        nota = (body.nota or "").strip()
        if body.fortat and not nota:
            raise HTTPException(422, "eligibilitatea forțată cere o notă")
        m.fortat = body.fortat
        if nota:
            a.nota = f"{a.nota}\n{nota}" if a.nota else nota
    if not poate_fi_alocat(m.eligibil, m.fortat, m.stare_derogare):
        m.alocat = False
    _recalculeaza(db, a)
    db.commit()
    return descrie_detaliu(db, a)


@router.put("/aplicatii/{id_aplicatie}/alocare", response_model=s.AplicatieDetaliu)
def aloca(id_aplicatie: int, body: s.Alocare, db: Session = Depends(get_db)) -> s.AplicatieDetaliu:
    a = aplicatia(db, id_aplicatie)
    _evaluabila(db, a)
    if body.id_pozitii and a.stare != "acceptat":
        raise HTTPException(422, "doar un aplicant acceptat se alocă pe poziții")
    materii = {m.id_pozitie: m for m in db.scalars(select(AplicatieMaterie).where(AplicatieMaterie.id_aplicatie == a.id_aplicatie))}
    for id_p in body.id_pozitii:
        m = materii.get(id_p)
        if m is None:
            raise HTTPException(422, "aplicantul nu a ales această materie")
        if not poate_fi_alocat(m.eligibil, m.fortat, m.stare_derogare):
            raise HTTPException(422, "materia e neeligibilă pentru aplicant și nu are derogare aprobată")
        if m.decizie == "respins":
            raise HTTPException(422, "aplicantul e respins la această materie")
    for id_p, m in materii.items():
        m.alocat = id_p in body.id_pozitii
    db.commit()
    return descrie_detaliu(db, a)
