"""Contul Orarului (tabela USER) pentru o sesiune SSO: creat la prima intrare, legat după email de
un cont vechi fără SSO, cu numele și rolurile SSO ținute la zi."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db.models import DepartamentPresetat, Profesor, User
from .permisiuni import ROL_REALM_VOLUNTAR


def _roluri(sesiune: dict[str, Any]) -> str:
    return json.dumps(
        {
            "realm": sorted(set(sesiune.get("roluri_realm") or ())),
            "client": sorted(set(sesiune.get("roluri_client") or ())),
        },
        ensure_ascii=False,
    )


def _dupa_sub(db: Session, sub: str) -> User | None:
    return db.scalar(select(User).where(User.sso_sub == sub))


def asigura_cont(db: Session, sesiune: dict[str, Any]) -> User:
    """Contul sesiunii, creat sau actualizat. Face commit doar când schimbă ceva.

    Un cont vechi, fără SSO, se leagă după email doar dacă Keycloak a verificat emailul:
    altfel oricine își pune emailul altcuiva ar moșteni rolul și permisiunile contului."""
    sub = str(sesiune["sub"])[:64]
    nume = (sesiune.get("nume") or "").strip()[:120] or "utilizator"
    email = (sesiune.get("email") or "").strip()[:180] or None
    roluri = _roluri(sesiune)

    u = _dupa_sub(db, sub)
    if u is None and email and sesiune.get("email_verificat"):
        u = db.scalar(select(User).where(User.email == email, User.sso_sub.is_(None)))
        if u is not None:
            u.sso_sub = sub
    if u is None:
        liber = email and db.scalar(select(User.id).where(User.email == email)) is None
        u = User(nume=nume, email=email if liber else None, sso_sub=sub)
        db.add(u)
    if u.nume != nume:
        u.nume = nume
    if u.roluri_sso != roluri:
        u.roluri_sso = roluri
    # voluntar ASMI (email @asmi.ro verificat, din SSO): doar un „student” urcă; un profesor
    # rămâne profesor, iar rolul nu se retrage automat (asta rămâne decizia unui admin)
    if ROL_REALM_VOLUNTAR in (sesiune.get("roluri_realm") or ()) and u.rol in (None, "student"):
        u.rol = "voluntar"
    # departamentul pus din importul voluntarilor, înainte să existe contul (emailul trebuie verificat)
    if email and sesiune.get("email_verificat") and u.id_departament is None:
        # fără flush: un cont nou trimis acum în bază n-ar mai apărea în `db.new` și n-ar primi commit
        with db.no_autoflush:
            presetat = db.get(DepartamentPresetat, email.lower())
        if presetat is not None:
            u.id_departament = presetat.id_departament
            db.delete(presetat)
    if db.new or db.dirty or db.deleted:
        try:
            db.commit()
        except IntegrityError:
            # prima intrare, în două cereri simultane: cealaltă a creat deja contul
            db.rollback()
            u = _dupa_sub(db, sub)
            if u is None:
                raise
    return u


def cont_existent(db: Session, sesiune: dict[str, Any]) -> User | None:
    """Contul sesiunii, fără să-l creeze."""
    sub = str(sesiune.get("sub") or "")[:64]
    return _dupa_sub(db, sub) if sub else None


def profesorul_contului(db: Session, id_user: int) -> Profesor | None:
    """Profesorul legat de cont (PROFESOR.ID_USER), dacă e unul."""
    return db.scalar(select(Profesor).where(Profesor.id_user == id_user).order_by(Profesor.nume).limit(1))
