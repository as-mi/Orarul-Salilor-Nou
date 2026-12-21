"""Rutele publice ale tutoriatelor: `/api/tutoriate/*`."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from . import mock
from . import schema as s
from .deps import cere_tutor

router = APIRouter(prefix="/api/tutoriate", tags=["tutoriate"])
#: Rutele unui tutoriat anume: doar tutorii lui și responsabilii.
TUTOR = [Depends(cere_tutor)]


@router.get("/campanie", response_model=s.TutoriatePublice)
def tutoriatele_campaniei() -> s.TutoriatePublice:
    return s.TutoriatePublice(campanie=mock.CAMPANIE, sursa="campanie", tutoriate=[mock.TUTORIAT])


@router.get("/aplica", response_model=s.Formular)
def formularul() -> s.Formular:
    return s.Formular(
        campanie=mock.CAMPANIE, deschis=True, motiv=None, grupa="Grupa 231", intrebari=[mock.INTREBARE],
        pozitii=[s.PozitiePublica(id=1, materie="ProgAlgo", specializare="INFO", an_studiu=1, eligibil=True, motiv=None)],
        zile=["Luni", "Marti", "Miercuri", "Joi", "Vineri"], sloturi=[8, 10, 12, 14, 16, 18], ocupate=[],
        aplicatie=None,
    )


@router.post("/aplica", response_model=s.AplicatieMea)
def aplica(_body: s.AplicatieTrimisa) -> s.AplicatieMea:
    return mock.APLICATIE_MEA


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
