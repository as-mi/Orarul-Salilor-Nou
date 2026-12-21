"""Cine are voie la ce, în tutoriate.

- **Responsabil de tutoriate** = permisiunea `tutoriate` (din SSO, rolul de client
  `responsabil-tutoriate`, sau acordată din „Utilizatori”); garda e pusă pe tot
  `/api/admin/tutoriate` (`app/admin/__init__.py`).
- **Tutor** = are un rând în TUTOR pentru tutoriatul cerut. `cere_tutor` lasă trecerea doar
  tutorilor acelui tutoriat și responsabililor.
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..conturi import asigura_cont
from ..db.engine import get_db
from ..db.models import Tutor, Tutoriat, User
from ..permisiuni import drepturi


def cont_conectat(request: Request, db: Session = Depends(get_db)) -> User:
    sesiune = utilizator_curent(request)
    if not sesiune or not sesiune.get("sub"):
        raise HTTPException(401, "trebuie să fii conectat")
    return asigura_cont(db, sesiune)


def e_responsabil(request: Request, db: Session) -> bool:
    sesiune = utilizator_curent(request)
    return bool(sesiune) and drepturi(db, sesiune).poate("tutoriate")


def cere_tutor(
    id_tutoriat: int, request: Request, u: User = Depends(cont_conectat), db: Session = Depends(get_db)
) -> User:
    """Garda rutelor unui tutoriat: tutorii lui sau un responsabil de tutoriate."""
    if db.get(Tutoriat, id_tutoriat) is None:
        raise HTTPException(404, "tutoriatul nu există")
    if e_responsabil(request, db):
        return u
    tine = db.scalar(select(Tutor.id_user).where(Tutor.id_user == u.id, Tutor.id_tutoriat == id_tutoriat))
    if tine is None:
        raise HTTPException(403, "poți modifica doar tutoriatele pe care le ții")
    return u
