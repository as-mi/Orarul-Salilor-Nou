"""Accesul la panoul de admin, pe permisiuni (vezi app/permisiuni.py).

- `cere_panou`: orice cont cu măcar o permisiune (sau admin); pus pe tot /api/admin.
- `cere_permisiune(*chei)`: o secțiune; ajunge oricare dintre chei.
- `cere_admin`: doar adminii din SSO (generatorul, schema bazei, blocarea sălilor).
- `utilizator_conectat`: sesiunea, fără verificări în plus; pentru rutele care au nevoie de
  numele autorului, după ce garda secțiunii a trecut.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..db.engine import get_db
from ..db.vocabular import CHEI_PERMISIUNE
from ..permisiuni import drepturi

Sesiune = dict[str, Any]


def utilizator_conectat(request: Request) -> Sesiune:
    user = utilizator_curent(request)
    if user is None:
        raise HTTPException(status_code=401, detail="neautentificat")
    return user


def cere_admin(request: Request) -> Sesiune:
    user = utilizator_conectat(request)
    if not user.get("e_admin"):
        raise HTTPException(status_code=403, detail="doar administratorii au acces")
    return user


def cere_panou(user: Sesiune = Depends(utilizator_conectat), db: Session = Depends(get_db)) -> Sesiune:
    if not drepturi(db, user).are_panou:
        raise HTTPException(status_code=403, detail="contul nu are acces la panoul de admin")
    return user


def cere_permisiune(*chei: str) -> Callable[..., Sesiune]:
    """Dependința unei secțiuni: `Depends(cere_permisiune("incarcare", "review"))`. O cheie
    necunoscută e o greșeală de programare, deci pică la import, nu la cerere."""
    if not chei or any(c not in CHEI_PERMISIUNE for c in chei):
        raise ValueError(f"permisiune necunoscută: {chei!r}")

    def dependenta(user: Sesiune = Depends(utilizator_conectat), db: Session = Depends(get_db)) -> Sesiune:
        d = drepturi(db, user)
        if not any(d.poate(c) for c in chei):
            raise HTTPException(status_code=403, detail=f"secțiunea cere permisiunea „{' / '.join(chei)}”")
        return user

    return dependenta
