"""Rutele responsabililor de tutoriate: `/api/admin/tutoriate/*`."""
from __future__ import annotations

from fastapi import APIRouter

from . import aplicatii, campanie, formular, mock, pozitii, rulari
from . import schema as s

router = APIRouter(prefix="/tutoriate", tags=["admin tutoriate"])
router.include_router(campanie.router)
router.include_router(pozitii.router)
router.include_router(formular.router)
router.include_router(aplicatii.router)
router.include_router(rulari.router)


# ---------------------------------------------------------------- planificarea


@router.post("/campanie/{id_campanie}/verifica", response_model=s.RezultatVerificare)
def verifica(id_campanie: int, _body: s.VerificareMutare) -> s.RezultatVerificare:
    return s.RezultatVerificare(conflicte=[], acoperire=[mock.ACOPERIRE])


@router.post("/campanie/{id_campanie}/publica", response_model=s.RezultatPublicare)
def publica(id_campanie: int, _body: s.Publicare) -> s.RezultatPublicare:
    return s.RezultatPublicare(publicate=1, campanie=mock.CAMPANIE)
