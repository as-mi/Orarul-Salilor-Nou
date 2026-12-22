"""Exportul Calendarului ASMI: fișier `.ics` sau abonament, într-o variantă pe rol.

- „Calendar ASMI”: evenimentele pentru toată lumea; oricine, și fără cont. Un singur link comun.
- „Calendar voluntari ASMI”: plus evenimentele pentru voluntari (rolul de realm `voluntar`).
- „Calendar CDDD ASMI”: plus evenimentele pentru CDDD (rolul `cddd`).

O variantă pe rol se cere doar cu rolul în sesiune (sau ca admin) și primește un link pe cont.
Feed-ul e descărcat de Google / Apple / Outlook fără cookie, deci rolul se verifică la fiecare
cerere după rolurile salvate pe cont la ultima conectare: cine nu-l mai are primește doar
evenimentele pentru toată lumea. Feed-ul conține doar evenimentele pe care le-ar vedea un cont
cu acel rol, nu și pe cele pentru anul sau specializarea cuiva.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..config import load_config
from ..db.engine import get_db
from ..db.models import AbonamentCalendar, User
from ..sso import ROLURI_ADMIN_EXTRA
from ..domain.calendar import Profil, Public, vede
from ..domain.ics import IntrareCalendar, scrie_calendar
from .calendar import evenimente_in, rezervari_ca_evenimente, roluri_cont, structura_ca_evenimente
from ..voluntari import chei_departamente
from .eu import cont_curent

router = APIRouter(prefix="/api/export/calendar-asmi", tags=["export calendar ASMI"])

#: Cât din trecut și din viitor intră în calendar.
INAPOI, INAINTE = timedelta(days=60), timedelta(days=400)


@dataclass(frozen=True)
class Varianta:
    nume: str
    descriere: str
    #: Rolul de realm cerut; None = pentru oricine.
    rol: str | None


VARIANTE: dict[str, Varianta] = {
    "public": Varianta("Calendar ASMI", "evenimentele ASMI pentru toată lumea", None),
    "voluntari": Varianta("Calendar voluntari ASMI", "evenimentele ASMI, plus cele pentru voluntari", "voluntar"),
    "cddd": Varianta("Calendar CDDD ASMI", "evenimentele ASMI, plus cele pentru CDDD", "cddd"),
}


class CerereCalendar(BaseModel):
    varianta: Literal["public", "voluntari", "cddd"] = "public"


def _poate(sesiune: dict[str, Any] | None, v: Varianta) -> bool:
    if v.rol is None:
        return True
    if not sesiune:
        return False
    return bool(sesiune.get("e_admin")) or v.rol in (sesiune.get("roluri_realm") or ())


def _profil(v: Varianta, departamente: frozenset[str] = frozenset()) -> Profil:
    """Cine „se uită” la calendar: un vizitator, sau un cont care are doar rolul variantei (la
    voluntari, și departamentele lui: al lui și cele cu training făcut)."""
    if v.rol is None:
        return Profil()
    return Profil(logat=True, roluri=frozenset({v.rol}), departamente=departamente if v.rol == "voluntar" else frozenset())


def _loc(e: dict) -> str:
    if e.get("sala"):
        return f"Sala {e['sala']['nume']}"
    if e.get("tip_loc") == "online":
        return e.get("link_loc") or ("Online · " + e["loc"] if e.get("loc") else "Online")
    return e.get("loc") or ""


def _descriere(e: dict, link_app: str) -> str:
    linii = []
    if e.get("descriere"):
        linii.append(e["descriere"])
    if e.get("tip_loc") == "online":
        linii.append("Online" + (f" · {e['loc']}" if e.get("loc") else "") + (f": {e['link_loc']}" if e.get("link_loc") else ""))
    elif e.get("tip_loc") == "extern" and e.get("loc"):
        harta = e.get("link_loc") or "https://www.google.com/maps/search/?api=1&query=" + quote(e["loc"])
        linii.append(f"Hartă: {harta}")
    if e.get("link"):
        linii.append(f"Mai multe detalii: {e['link']}")
    linii.append(f"În Calendarul ASMI: {link_app}")
    return "\n\n".join(linii)


def intrari(db: Session, v: Varianta, azi: date | None = None, departamente: frozenset[str] = frozenset()) -> list[IntrareCalendar]:
    """Evenimentele (și rezervările arătate în calendar) pe care le vede profilul variantei."""
    azi = azi or date.today()
    de, pana = azi - INAPOI, azi + INAINTE
    toate = evenimente_in(db, datetime.combine(de, time.min), datetime.combine(pana, time.max))
    toate += rezervari_ca_evenimente(db, de, pana) + structura_ca_evenimente(db, de, pana)
    profil = _profil(v, departamente)
    frontend = load_config().frontend_url
    domeniu = urlsplit(frontend).hostname or "orar"
    rezultat = []
    for e in toate:
        if not vede(e["public"], [Public(p["tip"], p["valoare"]) for p in e["publicuri"]], profil):
            continue
        inceput, sfarsit = datetime.fromisoformat(e["inceput"]), datetime.fromisoformat(e["sfarsit"])
        link_app = f"{frontend}/calendar?luna={e['inceput'][:7]}&e={quote(str(e['id']))}"
        rezultat.append(IntrareCalendar(
            uid=f"asmi-{e['id']}{'-' + str(e['an_repetare']) if e.get('an_repetare') else ''}@{domeniu}",
            inceput=inceput.date() if e["toata_ziua"] else inceput,
            sfarsit=sfarsit.date() if e["toata_ziua"] else sfarsit,
            titlu=e["titlu"],
            loc=_loc(e),
            descriere=_descriere(e, link_app),
            toata_ziua=e["toata_ziua"],
        ))
    return rezultat


def calendar_ics(
    db: Session, v: Varianta, continut: Varianta | None = None, departamente: frozenset[str] = frozenset()
) -> bytes:
    """Calendarul cu numele variantei `v` și evenimentele variantei `continut` (implicit `v`)."""
    descriere = f"Calendarul Asociației Studenților la Matematică și Informatică: {v.descriere}."
    return scrie_calendar(v.nume, descriere, intrari(db, continut or v, departamente=departamente))


def _varianta(c: CerereCalendar, request: Request) -> Varianta:
    v = VARIANTE[c.varianta]
    if not _poate(utilizator_curent(request), v):
        raise HTTPException(403, f"„{v.nume}” e doar pentru cei cu rolul „{v.rol}”")
    return v


@router.get("")
def variante(request: Request) -> dict:
    """Variantele pe care le poate exporta cine cere (după rolurile din sesiune)."""
    s = utilizator_curent(request)
    return {"variante": [
        {"id": k, "nume": v.nume, "descriere": v.descriere} for k, v in VARIANTE.items() if _poate(s, v)
    ]}


@router.post("/fisier")
def fisier(c: CerereCalendar, request: Request, db: Session = Depends(get_db)) -> Response:
    """Calendarul ca fișier `.ics` de importat o dată (copie fixă)."""
    from .export import _raspuns_ics

    v = _varianta(c, request)
    departamente = chei_departamente(db, cont_curent(request, db)) if v.rol == "voluntar" else frozenset()
    return _raspuns_ics(calendar_ics(db, v, departamente=departamente), v.nume, atasament=True)


@router.post("/abonament")
def aboneaza(c: CerereCalendar, request: Request, db: Session = Depends(get_db)) -> dict:
    """Linkul de abonament: unul comun pentru „Calendar ASMI”, unul pe cont pentru variantele pe rol."""
    from .export import linkuri

    v = _varianta(c, request)
    cont = cont_curent(request, db) if v.rol else None
    amprenta = hashlib.sha256(f"asmi|{c.varianta}|{cont.id if cont else ''}".encode()).hexdigest()
    ab = db.scalar(select(AbonamentCalendar).where(AbonamentCalendar.amprenta == amprenta))
    if ab is None:
        ab = AbonamentCalendar(
            token=secrets.token_urlsafe(24), amprenta=amprenta, context="asmi", slug=c.varianta,
            id_user=cont.id if cont else None,
        )
        db.add(ab)
        db.commit()
    return {"nume": v.nume, **linkuri(ab.token)}


def feed(db: Session, ab: AbonamentCalendar) -> tuple[bytes, str]:
    """Feed-ul unui abonament la Calendarul ASMI. Rolul se reverifică pe cont: fără el, doar
    evenimentele pentru toată lumea (numele rămâne, ca să nu apară un calendar nou)."""
    v = VARIANTE.get(ab.slug, VARIANTE["public"])
    continut = v
    departamente: frozenset[str] = frozenset()
    if v.rol is not None:
        cont = db.get(User, ab.id_user) if ab.id_user else None
        roluri = roluri_cont(cont) if cont else frozenset()
        # adminul e cel din SSO, ca la conectare (app/sso.py), nu rolul local din Orar
        admin = load_config().rol_admin in roluri or any(r in roluri for r in ROLURI_ADMIN_EXTRA)
        if cont is None or (v.rol not in roluri and not admin):
            continut = VARIANTE["public"]
        elif v.rol == "voluntar":
            # departamentul și trainingurile de acum, nu de la abonare
            departamente = chei_departamente(db, cont)
    return calendar_ics(db, v, continut, departamente), v.nume
