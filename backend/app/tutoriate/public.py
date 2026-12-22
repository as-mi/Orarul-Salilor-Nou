"""Rutele publice ale tutoriatelor: `/api/tutoriate/*`.

Rutele unui tutoriat anume (`/{id_tutoriat}/…`) au garda `cere_tutor`: doar tutorii lui și
responsabilii."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..conturi import asigura_cont
from ..db.engine import get_db
from . import anunturi, aplicare, certificat, exceptii, mele
from . import schema as s
from .publice import tutoriate_publice

router = APIRouter(prefix="/api/tutoriate", tags=["tutoriate"])
router.include_router(aplicare.router)
router.include_router(certificat.router)
router.include_router(mele.router)
router.include_router(exceptii.router)
router.include_router(anunturi.router)


@router.get("/campanie", response_model=s.TutoriatePublice)
def tutoriatele_campaniei(request: Request, db: Session = Depends(get_db)) -> s.TutoriatePublice:
    sesiune = utilizator_curent(request)
    u = asigura_cont(db, sesiune) if sesiune and sesiune.get("sub") else None
    return tutoriate_publice(db, u)
