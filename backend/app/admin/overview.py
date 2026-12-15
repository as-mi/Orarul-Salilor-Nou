"""Overview-ul panoului de admin: stări reale ale datelor."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import Grupa, Materie, Ora, Profesor, Sala, SursaOrar
from .sesizari import numar_noi
from .structura import termene

router = APIRouter(tags=["admin: overview"])


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    def numar(model) -> int:  # noqa: ANN001
        return db.scalar(select(func.count()).select_from(model)) or 0

    efectiva = perioada_efectiva(db)
    ultimul = db.scalar(select(SursaOrar).order_by(SursaOrar.ingestat_la.desc().nulls_last()).limit(1))
    return {
        "perioada": (
            {
                "an": efectiva.an_univ,
                "semestru": efectiva.semestru,
                "implicita": efectiva.implicita,
            }
            if efectiva
            else None
        ),
        "ultimul_import": (
            {
                "an": ultimul.an_univ,
                "semestru": ultimul.semestru,
                "sursa": ultimul.url,
                "ingestat_la": ultimul.ingestat_la.isoformat() if ultimul.ingestat_la else None,
            }
            if ultimul
            else None
        ),
        "termene": termene(db, date.today()),
        "numere": {
            "ore": numar(Ora),
            "sesizari_noi": numar_noi(db),
            "grupe": numar(Grupa),
            "sali": numar(Sala),
            "profesori": numar(Profesor),
            "materii": numar(Materie),
        },
    }
