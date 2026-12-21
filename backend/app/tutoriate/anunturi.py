"""Anunțuri scurte pe un tutoriat (#37): doar tutorii lui și responsabilii publică sau șterg.
Textul se păstrează ca text (interfața nu-l interpretează ca HTML), cel mult 1000 de caractere."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import TutoriatAnunt, User
from . import schema as s
from .deps import cere_tutor
from .publice import descrie_anunt

router = APIRouter()


@router.post("/{id_tutoriat}/anunturi", response_model=s.Anunt)
def adauga_anunt(id_tutoriat: int, body: s.AnuntNou, u: User = Depends(cere_tutor), db: Session = Depends(get_db)) -> s.Anunt:
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "anunțul e gol")
    a = TutoriatAnunt(id_tutoriat=id_tutoriat, text=text, id_autor=u.id, creat_la=datetime.now())
    db.add(a)
    db.commit()
    return descrie_anunt(db, a)


@router.delete("/{id_tutoriat}/anunturi/{id_anunt}", dependencies=[Depends(cere_tutor)])
def sterge_anunt(id_tutoriat: int, id_anunt: int, db: Session = Depends(get_db)) -> dict:
    a = db.get(TutoriatAnunt, id_anunt)
    if a is None or a.id_tutoriat != id_tutoriat:
        raise HTTPException(404, "anunțul nu există")
    db.delete(a)
    db.commit()
    return {"ok": True}
