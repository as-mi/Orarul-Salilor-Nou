"""Departamentele voluntarilor: descrierea lor pentru frontend și regulile comune (cheia, culoarea)."""
from __future__ import annotations

import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db.models import Departament, User, VoluntarTraining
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


def traininguri(db: Session, id_user: int) -> list[int]:
    return list(db.scalars(select(VoluntarTraining.id_departament).where(VoluntarTraining.id_user == id_user)))


def isi_alege_departamentul(sesiune: dict, u: User) -> bool:
    """Voluntarii își aleg singuri departamentul; CDDD (adminii) nu au unul."""
    return u.rol == "voluntar" and not sesiune.get("e_admin")


def chei_departamente(db: Session, u: User) -> frozenset[str]:
    """Departamentele ale căror evenimente le vede contul: al lui și cele cu training făcut."""
    ids = set(traininguri(db, u.id)) if u.id is not None else set()
    if u.id_departament is not None:
        ids.add(u.id_departament)
    if not ids:
        return frozenset()
    return frozenset(db.scalars(select(Departament.cheie).where(Departament.id.in_(ids))))


def verifica_departamente(db: Session, publicuri: list[tuple[str, str]]) -> None:
    """Un public `dep` trebuie să numească un departament existent."""
    chei = {v for t, v in publicuri if t == "dep"}
    if not chei:
        return
    existente = set(db.scalars(select(Departament.cheie).where(Departament.cheie.in_(chei))))
    if lipsa := sorted(chei - existente):
        raise HTTPException(422, "departament necunoscut: " + ", ".join(lipsa))
