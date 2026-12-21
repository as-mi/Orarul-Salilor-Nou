"""Exportul unui orar în calendar: fișier `.ics` descărcat sau abonament care se actualizează.

Grila paginii e pe o săptămână; aici fiecare activitate devine câte un eveniment în fiecare
zi didactică a semestrului în care **se ține** — aceeași regulă (`se_tine`) ca filtrul
„săptămâna curentă” de pe pagină: o activitate de săptămâni impare apare doar în săptămânile
impare, „sapt 1-7” doar în săptămânile 1–7, nimic în vacanțe și zilele libere.

Activitățile vin chiar din răspunsul paginii (`orar_grupa` / `orar_sala` / `orar_profesor` /
`orarul_meu`), deci calendarul arată exact ce arată orarul. Pe orarul unei grupe se aplică și
personalizarea studentului (ce a ascuns, ce tutoriate a ales), cu aceeași cheie ca în
`Personalizare.tsx`. „Orarul meu” (`context = meu`) e al contului conectat: personalizarea lui
e pe cont, iar abonamentul lui urmează orice schimbare a ei.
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
from ..db.models import AbonamentCalendar, User
from ..db.vocabular import ZILE
from ..domain.an_universitar import an_universitar_al
from ..domain.ics import IntrareCalendar, scrie_calendar
from ..domain.personalizare import cheie, vizibile
from ..domain.saptamani import CalendarAcademic, Saptamana, se_tine
from ..tutoriate.exceptii_orar import din_activitate
from .eu import cont_curent
from .orar import orar_grupa, orar_profesor, orar_sala
from .orar_meu import activitati_vizibile, orarul_meu

router = APIRouter(prefix="/api/export", tags=["export orar"])

FARA_STRUCTURA = (
    "Calendarul anului nu e completat încă pentru acest semestru, deci nu știm în ce date cad "
    "săptămânile. Exportul în calendar va fi disponibil după ce adminul completează Structura anului."
)
_RE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
#: Partea comună a numelui fiecărui calendar exportat („G141 · Orarul Sălilor ASMI”).
APLICATIA = "Orarul Sălilor ASMI"

Cheie = Annotated[str, StringConstraints(max_length=300)]


class CerereExport(BaseModel):
    context: Literal["grupa", "sala", "profesor", "meu"]
    #: Ce grupă / sală / profesor; la „Orarul meu” nu contează (e al contului conectat).
    slug: str = Field(default="", max_length=200)
    semigrupa: str | None = Field(default=None, max_length=8)
    #: Cheile activităților ascunse și ale tutoriatelor alese (vezi `Personalizare.tsx`).
    ascunse: list[Cheie] = Field(default_factory=list, max_length=500)
    tutoriate_alese: list[Cheie] = Field(default_factory=list, max_length=500)
    #: Fiecare oră ca eveniment pe toată ziua (în banda de sus a zilei), cu ora în titlu.
    toata_ziua: bool = False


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
    if a.get("adaugata"):
        linii.append(f"Adăugată din {a['adaugata']['sursa']}")
    if a.get("profesor"):
        linii.append(f"Profesor: {a['profesor']}")
    if context not in ("grupa", "meu") or a.get("pentru_tip") in ("optional", "tutoriat"):
        linii.append(f"Pentru: {a['pentru']}")
    linii.append(f"Frecvență: {_frecventa(a)}")
    if a.get("semigrupa"):
        linii.append(f"Semigrupa: {a['semigrupa'].replace('_', ' ')}")
    if a.get("sectiune"):
        linii.append(f"Secțiunea: {a['sectiune'].replace('_', ' ')}")
    linii.append(f"Orarul în aplicație: {link}")
    return "\n".join(linii)


def evenimente(
    activitati: list[dict], zile: list[tuple[date, Saptamana]], context: str, link: str, domeniu: str,
    *, toata_ziua: bool = False,
) -> list[IntrareCalendar]:
    rezultat = []
    for a in activitati:
        try:
            zi_saptamana = ZILE.index(a["zi"])
        except ValueError:
            continue
        inceput, sfarsit = time.fromisoformat(a["inceput"]), time.fromisoformat(a["sfarsit"])
        baza = a["materie"] + (f" ({a['tip']})" if a.get("tip") else "")
        if context not in ("grupa", "meu"):
            baza += f" · {a['pentru']}"
        mutari = {e.data: e for e in din_activitate(a.get("exceptii"))}
        for zi, sapt in zile:
            if zi.weekday() != zi_saptamana or not se_tine(a.get("frecventa"), a.get("saptamani"), sapt):
                continue
            # tutoriatele (#36): ședința anulată lipsește, cea mutată apare la noua dată și oră
            e = mutari.get(zi)
            if e is not None and (e.fel != "mutat" or e.data_noua is None):
                continue
            ziua, ora_i, ora_s, loc = zi, inceput, sfarsit, a.get("sala") or ""
            if e is not None:
                ziua, ora_i, ora_s, loc = e.data_noua, e.inceput_nou or inceput, e.sfarsit_nou or sfarsit, e.sala_noua or loc
            titlu = baza
            if toata_ziua:
                # în banda „toată ziua” nu se vede ora: o scriem în titlu (și ordonează orele zilei),
                # iar sala la final, ca să se vadă fără să deschizi evenimentul (după o eventuală mutare)
                titlu = f"{ora_i:%H:%M}–{ora_s:%H:%M} {baza}" + (f" · {loc}" if loc else "")
            # UID stabil: același eveniment, aceeași dată → același UID (fără dubluri la reabonare)
            uid = hashlib.sha1(f"{context}|{cheie(a)}|{a['pentru']}|{zi.isoformat()}".encode()).hexdigest()[:24]
            rezultat.append(IntrareCalendar(
                uid=f"{uid}@{domeniu}",
                inceput=ziua if toata_ziua else datetime.combine(ziua, ora_i),
                sfarsit=ziua if toata_ziua else datetime.combine(ziua, ora_s),
                titlu=titlu,
                loc=loc,
                descriere=_descriere(a, context, link),
                toata_ziua=toata_ziua,
            ))
    return rezultat


def _orar(db: Session, request: Request, c: CerereExport, cont: User | None) -> tuple[dict, list[dict]]:
    """Orarul cerut și activitățile lui care intră în calendar (după personalizare)."""
    if c.context == "meu":
        if cont is None:
            raise HTTPException(401, "trebuie să fii conectat")
        orar = orarul_meu(db, cont)
        if orar.get("grupa") is None and not orar.get("activitati"):
            raise HTTPException(404, "nu ți-ai ales încă grupa")
        return orar, activitati_vizibile(orar)
    if not c.slug:
        raise HTTPException(422, "lipsește orarul de exportat")
    if c.context == "grupa":
        orar = orar_grupa(c.slug, c.semigrupa, db)
        return orar, vizibile(orar["activitati"], set(c.ascunse), set(c.tutoriate_alese))
    orar = orar_sala(c.slug, request, db) if c.context == "sala" else orar_profesor(c.slug, db)
    return orar, orar["activitati"]


def nume_calendar(context: str, titlu: str, semigrupa: str | None = None) -> str:
    """Numele cu care apare calendarul: „G141 · Orarul Sălilor ASMI”, „G141 Gr1 · …”,
    „Amf.501 · …”, „Popescu Andrei · …”, „Orarul meu · …”."""
    if context == "meu":
        baza = "Orarul meu"
    elif context == "grupa" and titlu.startswith("Grupa "):
        baza = "G" + titlu.removeprefix("Grupa ").replace(" ", "")
    else:
        baza = titlu
    if context == "grupa" and semigrupa:
        baza += " " + semigrupa.replace("_", "")
    return f"{baza} · {APLICATIA}"


def _link_orar(c: CerereExport) -> str:
    if c.context == "meu":
        return f"{load_config().frontend_url}/orarul-meu"
    link = f"{load_config().frontend_url}/{c.context}/{quote(c.slug)}"
    return link + (f"?sg={quote(c.semigrupa)}" if c.context == "grupa" and c.semigrupa else "")


def calendar_ics(
    db: Session, request: Request, c: CerereExport, cont: User | None = None, *, gol_fara_structura: bool = False
) -> tuple[bytes, str]:
    """Calendarul `.ics` și numele lui. Fără structura anului: 409, sau un calendar gol (feed)."""
    orar, activitati = _orar(db, request, c, cont)
    per = orar["perioada"]
    zile = zile_didactice(calendar_academic(db), per["an"], per["semestru"])
    if not zile and not gol_fara_structura:
        raise HTTPException(409, FARA_STRUCTURA)
    nume = nume_calendar(c.context, orar["titlu"], c.semigrupa)
    domeniu = urlsplit(load_config().frontend_url).hostname or "orar"
    intrari = evenimente(activitati, zile, c.context, _link_orar(c), domeniu, toata_ziua=c.toata_ziua)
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


def _cont(c: CerereExport, request: Request, db: Session) -> User | None:
    """Contul conectat, doar pentru „Orarul meu” (401 fără); celelalte orare sunt publice."""
    return cont_curent(request, db) if c.context == "meu" else None


@router.post("/calendar")
def exporta_calendar(c: CerereExport, request: Request, db: Session = Depends(get_db)) -> Response:
    """Orarul ca fișier `.ics` de importat o dată în calendar (copie fixă)."""
    continut, nume = calendar_ics(db, request, c, _cont(c, request, db))
    return _raspuns_ics(continut, nume, atasament=True)


# ── abonamentele ───────────────────────────────────────────────────────────────────────


def _personalizare(c: CerereExport) -> tuple[list[str], list[str]]:
    """Personalizarea contează doar pe orarul unei grupe; normalizată (sortată, fără dubluri)."""
    if c.context != "grupa":
        return [], []
    return sorted(set(c.ascunse)), sorted(set(c.tutoriate_alese))


def _amprenta(c: CerereExport, cont: User | None) -> str:
    # `toata_ziua` intră doar când e bifat, ca abonamentele de dinainte să-și păstreze amprenta
    if cont is not None:  # „Orarul meu”: un abonament pe cont (pe variantă), oricum s-ar personaliza
        return hashlib.sha256(f"meu|{cont.id}{'|toata_ziua' if c.toata_ziua else ''}".encode()).hexdigest()
    ascunse, alese = _personalizare(c)
    config = {"context": c.context, "slug": c.slug, "semigrupa": c.semigrupa or None,
              "ascunse": ascunse, "tutoriate_alese": alese}
    if c.toata_ziua:
        config["toata_ziua"] = True
    return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def linkuri(token: str) -> dict:
    url = f"{load_config().frontend_url}/api/export/abonamente/{token}.ics"
    webcal = "webcal://" + url.split("://", 1)[1]
    # Google acceptă în `cid` doar webcal:// (cu https:// refuză: „Nu s-a putut adăuga
    # calendarul”); numele îl ia din X-WR-CALNAME după ce descarcă feed-ul.
    return {"url": url, "webcal": webcal, "google": "https://calendar.google.com/calendar/r?cid=" + quote(webcal, safe="")}


@router.post("/abonamente")
def aboneaza(c: CerereExport, request: Request, db: Session = Depends(get_db)) -> dict:
    """Un link de abonament pentru orarul ales; aceeași alegere primește același link."""
    cont = _cont(c, request, db)
    _, nume = calendar_ics(db, request, c, cont)  # orarul există și calendarul anului e completat
    amprenta = _amprenta(c, cont)
    ab = db.scalar(select(AbonamentCalendar).where(AbonamentCalendar.amprenta == amprenta))
    if ab is None:
        ascunse, alese = _personalizare(c)
        ab = AbonamentCalendar(
            token=secrets.token_urlsafe(24), amprenta=amprenta, context=c.context,
            slug="orarul-meu" if cont else c.slug, semigrupa=None if cont else c.semigrupa or None,
            ascunse=json.dumps(ascunse), tutoriate_alese=json.dumps(alese), id_user=cont.id if cont else None,
            toata_ziua=c.toata_ziua,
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
    if ab.context == "asmi":  # Calendarul ASMI, nu un orar
        from .export_calendar_asmi import feed

        continut, nume = feed(db, ab)
        ab.citit_la = datetime.now()
        db.commit()
        return _raspuns_ics(continut, nume, atasament=False)
    c = CerereExport(
        context=ab.context, slug=ab.slug, semigrupa=ab.semigrupa,  # type: ignore[arg-type]
        ascunse=json.loads(ab.ascunse), tutoriate_alese=json.loads(ab.tutoriate_alese), toata_ziua=ab.toata_ziua,
    )
    # „Orarul meu”: personalizarea de acum a contului (fără cookie: contul vine din abonament)
    cont = db.get(User, ab.id_user) if ab.context == "meu" and ab.id_user else None
    # Fără structura anului feed-ul rămâne valid, doar gol: un 409 l-ar face pe Google să
    # renunțe la abonament. Un orar care nu mai există dă 404 (din `orar_*`).
    continut, nume = calendar_ics(db, request, c, cont, gol_fara_structura=True)
    ab.citit_la = datetime.now()
    db.commit()
    return _raspuns_ics(continut, nume, atasament=False)
