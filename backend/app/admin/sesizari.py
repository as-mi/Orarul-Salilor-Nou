"""Coada sesizărilor (permisiunea `sesizari`): cele noi întâi, de la cea mai veche (prima venită,
prima tratată); o sesizare se marchează rezolvată sau respinsă, cu o notă, ori se redeschide."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import Sesizare, User
from ..permisiuni import drepturi
from .deps import utilizator_conectat

router = APIRouter(prefix="/sesizari", tags=["admin: sesizări"])

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]


def numar_noi(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Sesizare).where(Sesizare.stare == "noua")) or 0


def _descrie(s: Sesizare, trimisa_de: User | None, cu_email: bool) -> dict:
    return {
        "id": s.id,
        "creat_la": s.creat_la.isoformat(timespec="minutes"),
        "stare": s.stare,
        "pagina": s.pagina,
        "activitate": s.activitate,
        "activitatea_exista": s.id_ora is not None,
        "mesaj": s.mesaj,
        "contact": s.contact,
        # emailul unui cont îl vede doar cine gestionează conturile; ceilalți văd numele
        "trimisa_de": {"nume": trimisa_de.nume, "email": trimisa_de.email if cu_email else None} if trimisa_de else None,
        "tratata_de": s.tratata_de,
        "tratata_la": s.tratata_la.isoformat(timespec="minutes") if s.tratata_la else None,
        "nota": s.nota,
    }


@router.get("")
def coada(
    sesiune: Sesiune,
    db: Session = Depends(get_db),
    arata: Literal["noi", "toate"] = Query(default="noi"),
) -> dict:
    cerere = select(Sesizare, User).outerjoin(User, User.id == Sesizare.id_user)
    if arata == "noi":
        cerere = cerere.where(Sesizare.stare == "noua")
    # cele noi de la cea mai veche (prima venită, prima tratată); cele tratate de la cea mai recentă,
    # ca limita să taie istoria veche, nu pe cea de ieri
    noua = Sesizare.stare == "noua"
    cerere = cerere.order_by(
        Sesizare.stare != "noua", case((noua, Sesizare.creat_la)).asc(), Sesizare.creat_la.desc(), Sesizare.id.desc()
    ).limit(500)
    cu_email = drepturi(db, sesiune).poate("utilizatori")
    return {
        "sesizari": [_descrie(s, u, cu_email) for s, u in db.execute(cerere)],
        "nr_noi": numar_noi(db),
    }


class TratareIn(BaseModel):
    stare: Literal["noua", "rezolvata", "respinsa"]
    nota: str | None = Field(default=None, max_length=500)


@router.put("/{sid}")
def trateaza(sid: int, body: TratareIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    s = db.get(Sesizare, sid)
    if s is None:
        raise HTTPException(404, "sesizarea nu există")
    s.stare = body.stare
    if body.stare == "noua":
        s.tratata_de = s.tratata_la = None
    else:
        s.tratata_de = (sesiune.get("nume") or sesiune.get("email") or "admin")[:120]
        s.tratata_la = datetime.now()
    if body.nota is not None:
        s.nota = body.nota.strip()[:500] or None
    db.commit()
    trimisa_de = db.get(User, s.id_user) if s.id_user else None
    return _descrie(s, trimisa_de, drepturi(db, sesiune).poate("utilizatori"))
