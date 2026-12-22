"""Drepturile unui cont: ce vine din SSO (roluri de client și oficii) plus ce i-a acordat un admin
în Orar (tabela PERMISIUNE). Adminii (rolul de realm din ORAR_SSO_ROL_ADMIN) pot tot.

Preluat din `Orarul-Salilor/src/orar/web/sso.py`: o funcționalitate nouă cu rolul ei înseamnă
o cheie în `CHEI_PERMISIUNE` (vocabular), o intrare în `ROLURI_CLIENT` și rolul de client
adăugat în `../SSO-ASMI/scripts/configure-orarul.sh`.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db.models import PermisiuneModel, User
from .db.vocabular import CHEI_PERMISIUNE

#: Rolurile de client ale Orarului (clientul `orarul-salilor-web`) și permisiunea pe care o dau.
ROLURI_CLIENT = {
    "responsabil-tutoriate": "tutoriate",
    "incarcare": "incarcare",
    "review": "review",
    "editare": "editare",
    "orar-profesori": "orar_profesori",
    "sesizari": "sesizari",
    "evenimente": "evenimente",
    "statistici": "statistici",
    "structura": "structura",
    "utilizatori": "utilizatori",
}

#: Rolurile de realm care desemnează un oficiu, cu setul lor implicit de permisiuni. Un admin
#: adaugă apoi, per cont, permisiuni în plus din panou.
ROLURI_REALM_PERMISIUNI = {
    "administrator": ("incarcare", "review", "editare", "sesizari", "evenimente", "statistici", "structura"),
    "secretar": ("editare", "sesizari", "incarcare", "evenimente"),
    "decanat": ("statistici", "structura", "evenimente", "sesizari"),
}

#: Ce înseamnă fiecare cheie, pentru panoul „Utilizatori”.
ETICHETE = {
    "incarcare": "Încarcă un orar nou și alege orarul implicit",
    "review": "Coada de verificare a activităților citite automat",
    "editare": "Corecții manuale în orar",
    "orar_profesori": "Vede orarele profesorilor",
    "sesizari": "Tratează sesizările",
    "evenimente": "Calendarul ASMI și rezervările de săli",
    "statistici": "Statistici și filtre salvate",
    "structura": "Structura anului universitar",
    "tutoriate": "Responsabil de tutoriate",
    "utilizatori": "Conturi, roluri și permisiuni",
    "interfata": "Customizează interfața: fundalul și footerul pe perioade",
    "voluntari": "Voluntari: departamente, traininguri și roluri",
}

#: Rolurile locale care se dau din panou. „admin” vine doar din SSO.
ROLURI_LOCALE = ("student", "voluntar", "profesor")

#: Rolul de realm dat de SSO oricărui email @asmi.ro verificat (csv-role-mapper din SSO-ASMI,
#: linia `*@asmi.ro,voluntar`). Un cont „student” care îl are devine „voluntar” la conectare.
ROL_REALM_VOLUNTAR = "voluntar"

assert set(ETICHETE) == set(CHEI_PERMISIUNE), "ETICHETE trebuie să acopere CHEI_PERMISIUNE"
assert set(ROLURI_CLIENT.values()) <= set(CHEI_PERMISIUNE)
assert all(set(v) <= set(CHEI_PERMISIUNE) for v in ROLURI_REALM_PERMISIUNI.values())


def din_sso(realm: Iterable[str], client: Iterable[str]) -> frozenset[str]:
    """Permisiunile aduse de rolurile SSO: oficiile (realm) și rolurile de client."""
    rez: set[str] = set()
    for rol in realm:
        rez.update(ROLURI_REALM_PERMISIUNI.get(rol, ()))
    for rol in client:
        if rol in ROLURI_CLIENT:
            rez.add(ROLURI_CLIENT[rol])
    return frozenset(rez)


def acordate(db: Session, id_user: int) -> frozenset[str]:
    """Permisiunile date unui cont din panou."""
    return frozenset(db.scalars(select(PermisiuneModel.cheie).where(PermisiuneModel.id_user == id_user)))


@dataclass(frozen=True)
class Drepturi:
    e_admin: bool
    din_sso: frozenset[str]
    acordate: frozenset[str]

    @property
    def permisiuni(self) -> frozenset[str]:
        if self.e_admin:
            return frozenset(CHEI_PERMISIUNE)
        return self.din_sso | self.acordate

    def poate(self, cheie: str) -> bool:
        return cheie in self.permisiuni

    @property
    def are_panou(self) -> bool:
        """Are ce căuta în panoul de admin: e admin sau are măcar o permisiune."""
        return bool(self.permisiuni)


def drepturi(db: Session, sesiune: dict[str, Any]) -> Drepturi:
    """Drepturile sesiunii curente. Rolurile SSO vin din cookie-ul semnat, cele acordate din bază
    (după `sub`): un cont fără rând în USER n-are încă nimic acordat."""
    sub = str(sesiune.get("sub") or "")[:64]
    id_user = db.scalar(select(User.id).where(User.sso_sub == sub)) if sub else None
    return Drepturi(
        e_admin=bool(sesiune.get("e_admin")),
        din_sso=din_sso(sesiune.get("roluri_realm") or (), sesiune.get("roluri_client") or ()),
        acordate=acordate(db, id_user) if id_user is not None else frozenset(),
    )
