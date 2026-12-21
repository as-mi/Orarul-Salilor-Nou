"""Interogările comune ale tutoriatelor (fără FastAPI): folosite și de `app/auth.py`."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Tutor


def tutoriate_tinute(db: Session, id_user: int) -> list[int]:
    """Tutoriatele pe care le ține contul (pentru meniul tutorului)."""
    return sorted(db.scalars(select(Tutor.id_tutoriat).where(Tutor.id_user == id_user)))
