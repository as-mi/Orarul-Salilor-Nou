"""Rutele publice ale tutoriatelor: `/api/tutoriate/*`."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..conturi import asigura_cont
from ..db.engine import get_db

from . import aplicare, mock
from . import schema as s
from .deps import cere_tutor
from .publice import tutoriate_publice

router = APIRouter(prefix="/api/tutoriate", tags=["tutoriate"])
#: Rutele unui tutoriat anume: doar tutorii lui și responsabilii.
TUTOR = [Depends(cere_tutor)]
router.include_router(aplicare.router)


@router.get("/campanie", response_model=s.TutoriatePublice)
def tutoriatele_campaniei(request: Request, db: Session = Depends(get_db)) -> s.TutoriatePublice:
    sesiune = utilizator_curent(request)
    u = asigura_cont(db, sesiune) if sesiune and sesiune.get("sub") else None
    return tutoriate_publice(db, u)


@router.get("/mele", response_model=s.TutoriateleMele)
def tutoriatele_mele() -> s.TutoriateleMele:
    return s.TutoriateleMele(tutoriate=[mock.TUTORIAT_MEU])


@router.put("/{id_tutoriat}", response_model=s.TutoriatMeu, dependencies=TUTOR)
def modifica_tutoriatul(id_tutoriat: int, _body: s.TutoriatModificare) -> s.TutoriatMeu:
    return mock.TUTORIAT_MEU


@router.post("/{id_tutoriat}/exceptii", response_model=s.Exceptie, dependencies=TUTOR)
def adauga_exceptie(id_tutoriat: int, _body: s.ExceptieNoua) -> s.Exceptie:
    return mock.EXCEPTIE


@router.delete("/{id_tutoriat}/exceptii/{id_exceptie}", dependencies=TUTOR)
def sterge_exceptie(id_tutoriat: int, id_exceptie: int) -> dict:
    return {"ok": True}


@router.post("/{id_tutoriat}/anunturi", response_model=s.Anunt, dependencies=TUTOR)
def adauga_anunt(id_tutoriat: int, _body: s.AnuntNou) -> s.Anunt:
    return mock.ANUNT


@router.delete("/{id_tutoriat}/anunturi/{id_anunt}", dependencies=TUTOR)
def sterge_anunt(id_tutoriat: int, id_anunt: int) -> dict:
    return {"ok": True}
