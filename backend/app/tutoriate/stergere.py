"""Ștergerea unei campanii (#56). Tot ce ține de campanie (pozițiile, formularul, aplicațiile cu
certificatele lor, rulările planificării, tutoriatele publicate cu excepțiile și anunțurile lor)
pleacă odată cu ea, prin `ON DELETE CASCADE`. Înainte, pagina arată bilanțul a ce se pierde."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import (
    AplicatieTutoriat, CampanieTutoriate, FormularIntrebare, PozitieTutoriat, Tutoriat, TutoriatPlanificare,
)
from . import schema as s
from .campanie import _numara, campania
from .rulari import IN_LUCRU

router = APIRouter()


def bilant(db: Session, c: CampanieTutoriate) -> s.BilantStergere:
    def cate(model) -> int:
        return _numara(db, model, model.id_campanie == c.id_campanie)

    aplicatii, tutoriate = cate(AplicatieTutoriat), cate(Tutoriat)
    return s.BilantStergere(
        nr_pozitii=cate(PozitieTutoriat), nr_intrebari=cate(FormularIntrebare), nr_aplicatii=aplicatii,
        nr_tutoriate=tutoriate, nr_rulari=cate(TutoriatPlanificare), pierde_date=bool(aplicatii or tutoriate),
    )


@router.get("/campanie/{id_campanie}/stergere", response_model=s.BilantStergere)
def bilantul_stergerii(id_campanie: int, db: Session = Depends(get_db)) -> s.BilantStergere:
    return bilant(db, campania(db, id_campanie))


@router.delete("/campanie/{id_campanie}")
def sterge_campania(id_campanie: int, db: Session = Depends(get_db)) -> dict:
    c = campania(db, id_campanie)
    in_lucru = _numara(db, TutoriatPlanificare, TutoriatPlanificare.id_campanie == c.id_campanie,
                       TutoriatPlanificare.stare.in_(IN_LUCRU))
    if in_lucru:
        raise HTTPException(409, "planificarea rulează pentru această campanie: anuleaz-o înainte de ștergere")
    db.delete(c)
    db.commit()
    return {"ok": True}
