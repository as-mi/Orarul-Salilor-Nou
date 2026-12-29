"""Selecția tutorilor pe materie, după criteriile alese de responsabili (#27, #28).

- `GET/PUT /campanie/{id}/criterii`: ordinea criteriilor (nota, orele de practică, câte materii
  vrea, motivație și recomandare);
- `GET /pozitii/{id}/candidati`: cine a aplicat la materie, ordonat după criterii;
- `PUT /aplicatii/{id}/punctaj`: punctajul responsabililor pentru motivație și recomandare.

Aceeași ordine o folosește planificarea: între candidații unei materii îi preferă pe primii."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import CampanieTutoriate, Materie, PozitieTutoriat
from ..domain.criterii import CRITERII, din_json, valideaza
from . import schema as s
from .aplicatii import aplicatia
from .campanie import campania
from .clasament import candidatii_pozitiei

router = APIRouter()


def _descrie(criterii: tuple[str, ...]) -> s.Criterii:
    return s.Criterii(criterii=[s.Criteriu(cheie=k, eticheta=CRITERII[k]) for k in criterii])


@router.get("/campanie/{id_campanie}/criterii", response_model=s.Criterii)
def criteriile(id_campanie: int, db: Session = Depends(get_db)) -> s.Criterii:
    return _descrie(din_json(campania(db, id_campanie).criterii))


@router.put("/campanie/{id_campanie}/criterii", response_model=s.Criterii)
def salveaza_criteriile(id_campanie: int, body: s.CriteriiNoi, db: Session = Depends(get_db)) -> s.Criterii:
    c = campania(db, id_campanie)
    try:
        ordine = valideaza(body.criterii)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    c.criterii = json.dumps(list(ordine))
    db.commit()
    return _descrie(ordine)


@router.get("/pozitii/{id_pozitie}/candidati", response_model=s.CandidatiPozitie)
def candidatii(id_pozitie: int, db: Session = Depends(get_db)) -> s.CandidatiPozitie:
    p = db.get(PozitieTutoriat, id_pozitie)
    if p is None:
        raise HTTPException(404, "poziția nu există")
    criterii = din_json(db.get(CampanieTutoriate, p.id_campanie).criterii)
    m = db.get(Materie, p.id_materie)
    return s.CandidatiPozitie(
        id_pozitie=p.id_pozitie, materie=m.nume if m else "?", specializare=p.specializare, an_studiu=p.an_studiu,
        nr_tutoriate=p.nr_tutoriate, criterii=_descrie(criterii).criterii, candidati=candidatii_pozitiei(db, p, criterii),
    )


@router.put("/aplicatii/{id_aplicatie}/punctaj", response_model=s.Punctaj)
def puncteaza(id_aplicatie: int, body: s.Punctaj, db: Session = Depends(get_db)) -> s.Punctaj:
    a = aplicatia(db, id_aplicatie)
    a.punctaj = body.punctaj
    db.commit()
    return s.Punctaj(punctaj=a.punctaj)
