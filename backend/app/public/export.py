"""Exportul unui orar în calendar: fișier `.ics` descărcat sau abonament care se actualizează.

Grila paginii e pe o săptămână; aici fiecare activitate devine câte un eveniment în fiecare
zi didactică a semestrului în care **se ține** — aceeași regulă (`se_tine`) ca filtrul
„săptămâna curentă” de pe pagină: o activitate de săptămâni impare apare doar în săptămânile
impare, „sapt 1-7” doar în săptămânile 1–7, nimic în vacanțe și zilele libere.

Activitățile vin chiar din răspunsul paginii (`orar_grupa` / `orar_sala` / `orar_profesor`),
deci calendarul arată exact ce arată orarul. Pe orarul unei grupe se aplică și personalizarea
studentului (ce a ascuns, ce tutoriate a ales), cu aceeași cheie ca în `Personalizare.tsx`.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import unicodedata
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import load_config
from ..db.engine import get_db
from ..db.interogari import calendar_academic
from ..db.models import AbonamentCalendar
from ..db.vocabular import ZILE
from ..domain.an_universitar import an_universitar_al
from ..domain.ics import IntrareCalendar, scrie_calendar
from ..domain.saptamani import CalendarAcademic, Saptamana, se_tine
from .orar import orar_grupa, orar_profesor, orar_sala

router = APIRouter(prefix="/api/export", tags=["export orar"])

FARA_STRUCTURA = (
    "Calendarul anului nu e completat încă pentru acest semestru, deci nu știm în ce date cad "
    "săptămânile. Exportul în calendar va fi disponibil după ce adminul completează Structura anului."
)
_RE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,64}$")

Cheie = Annotated[str, StringConstraints(max_length=300)]


class CerereExport(BaseModel):
    context: Literal["grupa", "sala", "profesor"]
    slug: str = Field(min_length=1, max_length=200)
    semigrupa: str | None = Field(default=None, max_length=8)
    #: Cheile activităților ascunse și ale tutoriatelor alese (vezi `Personalizare.tsx`).
    ascunse: list[Cheie] = Field(default_factory=list, max_length=500)
    tutoriate_alese: list[Cheie] = Field(default_factory=list, max_length=500)


# ── personalizarea (port din frontend/src/orar/Personalizare.tsx) ─────────────────────────


def _fara_diacritice(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def categorie(a: dict) -> str | None:
    """Categoria unei activități, după pachetul care o deține; None = nu e dintr-un pachet."""
    if a.get("pentru_tip") == "tutoriat":
        return "tutoriate"
    if a.get("pentru_tip") != "optional":
        return None
    p = _fara_diacritice(a.get("pentru") or "")
    if "limbi" in p:
        return "limbi"
    if "facultativ" in p:
        return "facultative"
    return "optionale"


def cheie(a: dict) -> str:
    """Aceeași cheie ca `cheie()` din `Personalizare.tsx` (stabilă între importuri)."""
    parti = [a["materie"], a.get("tip") or "", a["zi"], a["inceput"], a["sfarsit"], a.get("semigrupa") or ""]
    if a.get("sectiune"):
        parti.append(a["sectiune"])
    return "|".join(parti)


def vizibile(activitati: list[dict], ascunse: set[str], tutoriate_alese: set[str]) -> list[dict]:
    """Ce vede studentul: tutoriatele doar cele alese, din pachete doar ce n-a ascuns."""
    rezultat = []
    for a in activitati:
        cat = categorie(a)
        if cat == "tutoriate":
            if cheie(a) in tutoriate_alese:
                rezultat.append(a)
        elif cat is None or cheie(a) not in ascunse:
            rezultat.append(a)
    return rezultat


# ── zilele semestrului și evenimentele ─────────────────────────────────────────────────


def zile_didactice(cal: CalendarAcademic, an_univ: str, semestru: int) -> list[tuple[date, Saptamana]]:
    """Zilele de activitate didactică ale semestrului (luni–sâmbătă), cu săptămâna lor academică.

    Doar din structura anului: zilele libere și vacanțele din interiorul semestrului lipsesc
    (`perioada()` le preferă pe ele celei didactice)."""
    zile: dict[date, Saptamana] = {}
    for p in cal.perioade:
        if p.fel != "didactica" or not p.generala or p.semestru != semestru:
            continue
        if (p.an or an_universitar_al(p.inceput)) != an_univ:
            continue
        zi = p.inceput
        while zi <= p.sfarsit:
            per = cal.perioada(zi)
            sapt = cal.saptamana(zi)
            if zi.weekday() < 6 and per is not None and per.fel == "didactica" and sapt is not None:
                zile[zi] = sapt
            zi += timedelta(days=1)
    return sorted(zile.items())


def _frecventa(a: dict) -> str:
    parti = []
    if a.get("frecventa") == "SI":
        parti.append("săptămânile impare")
    elif a.get("frecventa") == "SP":
        parti.append("săptămânile pare")
    if a.get("saptamani"):
        parti.append(a["saptamani"])
    return ", ".join(parti) or "în fiecare săptămână"


def _descriere(a: dict, context: str, link: str) -> str:
    linii = []
    if a.get("profesor"):
        linii.append(f"Profesor: {a['profesor']}")
    if context != "grupa" or a.get("pentru_tip") in ("optional", "tutoriat"):
        linii.append(f"Pentru: {a['pentru']}")
    linii.append(f"Frecvență: {_frecventa(a)}")
    if a.get("semigrupa"):
        linii.append(f"Semigrupa: {a['semigrupa'].replace('_', ' ')}")
    if a.get("sectiune"):
        linii.append(f"Secțiunea: {a['sectiune'].replace('_', ' ')}")
    linii.append(f"Orarul în aplicație: {link}")
    return "\n".join(linii)


def evenimente(
    activitati: list[dict], zile: list[tuple[date, Saptamana]], context: str, link: str, domeniu: str
) -> list[IntrareCalendar]:
    rezultat = []
    for a in activitati:
        try:
            zi_saptamana = ZILE.index(a["zi"])
        except ValueError:
            continue
        inceput, sfarsit = time.fromisoformat(a["inceput"]), time.fromisoformat(a["sfarsit"])
        titlu = a["materie"] + (f" ({a['tip']})" if a.get("tip") else "")
        if context != "grupa":
            titlu += f" · {a['pentru']}"
        for zi, sapt in zile:
            if zi.weekday() != zi_saptamana or not se_tine(a.get("frecventa"), a.get("saptamani"), sapt):
                continue
            # UID stabil: același eveniment, aceeași dată → același UID (fără dubluri la reabonare)
            uid = hashlib.sha1(f"{context}|{cheie(a)}|{a['pentru']}|{zi.isoformat()}".encode()).hexdigest()[:24]
            rezultat.append(IntrareCalendar(
                uid=f"{uid}@{domeniu}",
                inceput=datetime.combine(zi, inceput),
                sfarsit=datetime.combine(zi, sfarsit),
                titlu=titlu,
                loc=a.get("sala") or "",
                descriere=_descriere(a, context, link),
            ))
    return rezultat


def _orar(db: Session, request: Request, c: CerereExport) -> dict:
    if c.context == "grupa":
        return orar_grupa(c.slug, c.semigrupa, db)
    if c.context == "sala":
        return orar_sala(c.slug, request, db)
    return orar_profesor(c.slug, db)


def nume_calendar(orar: dict, c: CerereExport) -> str:
    return "Orar · " + orar["titlu"] + (f" · {c.semigrupa.replace('_', ' ')}" if c.semigrupa else "")


def _link_orar(c: CerereExport) -> str:
    link = f"{load_config().frontend_url}/{c.context}/{quote(c.slug)}"
    return link + (f"?sg={quote(c.semigrupa)}" if c.context == "grupa" and c.semigrupa else "")


def calendar_ics(
    db: Session, request: Request, c: CerereExport, *, gol_fara_structura: bool = False
) -> tuple[bytes, str]:
    """Calendarul `.ics` și numele lui. Fără structura anului: 409, sau un calendar gol (feed)."""
    orar = _orar(db, request, c)
    per = orar["perioada"]
    zile = zile_didactice(calendar_academic(db), per["an"], per["semestru"])
    if not zile and not gol_fara_structura:
        raise HTTPException(409, FARA_STRUCTURA)
    activitati = orar["activitati"]
    if c.context == "grupa":
        activitati = vizibile(activitati, set(c.ascunse), set(c.tutoriate_alese))
    nume = nume_calendar(orar, c)
    domeniu = urlsplit(load_config().frontend_url).hostname or "orar"
    intrari = evenimente(activitati, zile, c.context, _link_orar(c), domeniu)
    descriere = f"{orar['subtitlu']} · {per['an']}, semestrul {per['semestru']}"
    return scrie_calendar(nume, descriere, intrari), nume


def nume_fisier(nume: str) -> str:
    curat = re.sub(r'[\\/:*?"<>|]+', "", nume.replace(" · ", " - ")).strip()
    return f"{curat or 'Orar'}.ics"


def _raspuns_ics(continut: bytes, nume: str, *, atasament: bool) -> Response:
    fisier = nume_fisier(nume)
    antete = {"Cache-Control": "private, max-age=900"}
    if atasament:
        # numele cu diacritice în filename* (RFC 5987), cu o rezervă ASCII pentru clienții vechi
        ascii_ = unicodedata.normalize("NFD", fisier).encode("ascii", "ignore").decode() or "orar.ics"
        antete["Content-Disposition"] = f"attachment; filename=\"{ascii_}\"; filename*=UTF-8''{quote(fisier)}"
    return Response(continut, media_type="text/calendar; charset=utf-8", headers=antete)


@router.post("/calendar")
def exporta_calendar(c: CerereExport, request: Request, db: Session = Depends(get_db)) -> Response:
    """Orarul ca fișier `.ics` de importat o dată în calendar (copie fixă)."""
    continut, nume = calendar_ics(db, request, c)
    return _raspuns_ics(continut, nume, atasament=True)


# ── abonamentele ───────────────────────────────────────────────────────────────────────


def _personalizare(c: CerereExport) -> tuple[list[str], list[str]]:
    """Personalizarea contează doar pe orarul unei grupe; normalizată (sortată, fără dubluri)."""
    if c.context != "grupa":
        return [], []
    return sorted(set(c.ascunse)), sorted(set(c.tutoriate_alese))


def _amprenta(c: CerereExport) -> str:
    ascunse, alese = _personalizare(c)
    config = {"context": c.context, "slug": c.slug, "semigrupa": c.semigrupa or None,
              "ascunse": ascunse, "tutoriate_alese": alese}
    return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def linkuri(token: str) -> dict:
    url = f"{load_config().frontend_url}/api/export/abonamente/{token}.ics"
    webcal = "webcal://" + url.split("://", 1)[1]
    return {"url": url, "webcal": webcal, "google": "https://calendar.google.com/calendar/r?cid=" + quote(webcal, safe="")}


@router.post("/abonamente")
def aboneaza(c: CerereExport, request: Request, db: Session = Depends(get_db)) -> dict:
    """Un link de abonament pentru orarul ales; aceeași alegere primește același link."""
    _, nume = calendar_ics(db, request, c)  # orarul există și calendarul anului e completat
    amprenta = _amprenta(c)
    ab = db.scalar(select(AbonamentCalendar).where(AbonamentCalendar.amprenta == amprenta))
    if ab is None:
        ascunse, alese = _personalizare(c)
        ab = AbonamentCalendar(
            token=secrets.token_urlsafe(24), amprenta=amprenta, context=c.context, slug=c.slug,
            semigrupa=c.semigrupa or None, ascunse=json.dumps(ascunse), tutoriate_alese=json.dumps(alese),
        )
        db.add(ab)
        db.commit()
    return {"nume": nume, **linkuri(ab.token)}


@router.get("/abonamente/{fisier}")
def feed_abonament(fisier: str, request: Request, db: Session = Depends(get_db)) -> Response:
    """Feed-ul citit de Google / Apple / Outlook: orarul curent, refăcut la fiecare cerere."""
    token = fisier.removesuffix(".ics")
    if not _RE_TOKEN.match(token):
        raise HTTPException(404, "abonamentul nu există")
    ab = db.scalar(select(AbonamentCalendar).where(AbonamentCalendar.token == token))
    if ab is None:
        raise HTTPException(404, "abonamentul nu există")
    c = CerereExport(
        context=ab.context, slug=ab.slug, semigrupa=ab.semigrupa,  # type: ignore[arg-type]
        ascunse=json.loads(ab.ascunse), tutoriate_alese=json.loads(ab.tutoriate_alese),
    )
    # Fără structura anului feed-ul rămâne valid, doar gol: un 409 l-ar face pe Google să
    # renunțe la abonament. Un orar care nu mai există dă 404 (din `orar_*`).
    continut, nume = calendar_ics(db, request, c, gol_fara_structura=True)
    ab.citit_la = datetime.now()
    db.commit()
    return _raspuns_ics(continut, nume, atasament=False)
