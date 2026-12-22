"""Departamentele voluntarilor: descrierea lor pentru frontend și regulile comune (cheia, culoarea)."""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db.models import Departament
from .domain.slug import slug_unic

CULOARE = re.compile(r"#[0-9a-fA-F]{6}")


def descrie_departament(d: Departament) -> dict:
    return {"id": d.id, "cheie": d.cheie, "nume": d.nume, "culoare": d.culoare, "ordine": d.ordine, "activ": d.activ}


def departamente(db: Session) -> list[Departament]:
    """Toate, în ordinea de afișare (și cele dezactivate: evenimentele lor încă se arată)."""
    return list(db.scalars(select(Departament).order_by(Departament.ordine, Departament.nume)))


def cheie_noua(db: Session, nume: str) -> str:
    """Cheia din nume („Design & PR” → „design-pr”), unică; nu se mai schimbă după."""
    existente = set(db.scalars(select(Departament.cheie)))
    return slug_unic(nume, existente.__contains__, max_len=30)
