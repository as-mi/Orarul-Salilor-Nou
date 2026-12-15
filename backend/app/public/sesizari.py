"""Sesizări: oricine semnalează o problemă de sub un orar (grupă, sală, profesor); cine are
permisiunea `sesizari` le tratează (app/admin/sesizari.py).

Trimiterea e publică: nu ceri cont ca să spui că o sală e greșită. De aceea are câteva frâne:
- un câmp-capcană (`website`) pe care îl completează doar roboții: primesc „trimis”, dar nu se
  salvează nimic;
- doar corp JSON, deci un formular HTML de pe alt site nu poate trimite;
- limite de lungime și cel mult LIMITA încercări pe client (și LIMITA_GLOBALA pe toți) într-o
  FEREASTRA de timp; se numără și cele greșite. Contorul stă în memoria procesului: corect cu
  un singur worker, cum rulează proiectul.
"""
from __future__ import annotations

import re
import socket
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..config import load_config
from ..conturi import asigura_cont
from ..db.engine import get_db
from ..db.models import Sesizare
from .orar import orar_grupa, orar_profesor, orar_sala

router = APIRouter(prefix="/api/sesizari", tags=["sesizări"])

MESAJ_MIN, MESAJ_MAX = 5, 1000
CONTACT_MAX = 180
#: Cel mult LIMITA sesizări pe client în FEREASTRA secunde.
LIMITA, FEREASTRA = 5, 10 * 60
#: Peste toți clienții la un loc, în aceeași fereastră: plafonul de creștere al tabelei.
LIMITA_GLOBALA = 100
#: Câți clienți ține minte limitarea; plin de clienți activi => refuz, nu creștere.
MAX_CLIENTI = 5_000

#: `grupa/<slug>`, `sala/<slug>` sau `profesor/<slug>`; slugurile au doar litere mici, cifre, „-”.
_PAGINA = re.compile(r"^(grupa|sala|profesor)/([a-z0-9][a-z0-9-]{0,139})$")

_trimiteri: dict[str, deque[float]] = defaultdict(deque)
_toate: deque[float] = deque()
_lacat = threading.Lock()
_proxy_cache: tuple[float, set[str]] = (0.0, set())


def uita_trimiterile() -> None:
    """Golește contorul limitării (pentru teste)."""
    with _lacat:
        _trimiteri.clear()
        _toate.clear()


def _proxy_de_incredere() -> set[str]:
    """IP-urile din ORAR_PROXY_IPS; numele de host (serviciul `frontend` din Docker) se rezolvă
    și se țin minte un minut, pentru că IP-ul containerului se schimbă la repornire."""
    global _proxy_cache
    acum = time.monotonic()
    if acum - _proxy_cache[0] < 60:
        return _proxy_cache[1]
    ips: set[str] = set()
    for x in load_config().proxy_ips:
        try:
            ips.update(i[4][0] for i in socket.getaddrinfo(x, None))
        except OSError:
            ips.add(x)
    _proxy_cache = (acum, ips)
    return ips


def _client(request: Request) -> str:
    """Cheia limitării: IP-ul de la care vine conexiunea. Doar de la un proxy de încredere
    (ORAR_PROXY_IPS) luăm X-Forwarded-For, și anume ultima intrare: pe ea a adăugat-o proxy-ul;
    tot ce e înaintea ei a scris clientul și poate fi falsificat."""
    ip = request.client.host if request.client else "necunoscut"
    if ip in _proxy_de_incredere():
        inaintat = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if inaintat:
            return inaintat[:64]
    return ip


def _curata(coada: deque[float], acum: float) -> None:
    while coada and acum - coada[0] >= FEREASTRA:
        coada.popleft()


def _prea_multe(cheie: str) -> bool:
    acum = time.monotonic()
    with _lacat:
        _curata(_toate, acum)
        if len(_toate) >= LIMITA_GLOBALA:
            return True
        if cheie not in _trimiteri and len(_trimiteri) >= MAX_CLIENTI:
            for k in [k for k, v in _trimiteri.items() if not v or acum - v[-1] >= FEREASTRA]:
                del _trimiteri[k]
            if len(_trimiteri) >= MAX_CLIENTI:
                return True
        recente = _trimiteri[cheie]
        _curata(recente, acum)
        if len(recente) >= LIMITA:
            return True
        recente.append(acum)
        _toate.append(acum)
        return False


def descrie_activitatea(a: dict[str, Any]) -> str:
    """O activitate din orarul public, în cuvinte: rămâne în sesizare după ce ORA dispare."""
    parti = [
        f"{a['materie']}" + (f" ({a['tip']})" if a.get("tip") else ""),
        f"{a['zi']} {a['inceput']}-{a['sfarsit']}",
        a.get("sala"),
        a.get("profesor"),
        a.get("pentru"),
        {"SI": "săpt. impare", "SP": "săpt. pare"}.get(a.get("frecventa") or ""),
        a.get("semigrupa"),
    ]
    return " · ".join(p for p in parti if p)[:300]


def _activitatile_paginii(request: Request, db: Session, pagina: str) -> dict[int, dict[str, Any]]:
    """Activitățile pe care le vede vizitatorul pe pagina dată (aceeași logică ca orarul public).
    O pagină care nu e un orar existent e refuzată."""
    m = _PAGINA.match(pagina)
    if m is None:
        raise HTTPException(422, "sesizarea se trimite de pe orarul unei grupe, săli sau al unui profesor")
    context, slug = m.groups()
    try:
        if context == "grupa":
            orar = orar_grupa(slug, None, db)
        elif context == "sala":
            orar = orar_sala(slug, request, db)
        else:
            orar = orar_profesor(slug, db)
    except HTTPException as e:
        if e.status_code == 404:
            raise HTTPException(422, "orarul de pe care trimiți sesizarea nu există") from e
        raise
    return {a["id"]: a for a in orar["activitati"]}


class SesizareIn(BaseModel):
    pagina: str = Field(max_length=200)
    id_ora: int | None = None
    mesaj: str = Field(max_length=MESAJ_MAX + 100)
    contact: str | None = Field(default=None, max_length=CONTACT_MAX)
    #: Capcana pentru roboți: câmp ascuns, oamenii îl lasă gol.
    website: str | None = Field(default=None, max_length=500)

    @field_validator("mesaj")
    @classmethod
    def _mesaj(cls, v: str) -> str:
        v = v.strip()
        if len(v) < MESAJ_MIN:
            raise ValueError("scrie în câteva cuvinte care e problema")
        if len(v) > MESAJ_MAX:
            raise ValueError(f"mesajul e prea lung (cel mult {MESAJ_MAX} de caractere)")
        return v


@router.post("", status_code=201)
def trimite(body: SesizareIn, request: Request, db: Session = Depends(get_db)) -> dict:
    # limita întâi: și încercările greșite costă o căutare în orar
    if _prea_multe(_client(request)):
        raise HTTPException(429, "Ai trimis mai multe sesizări la rând. Încearcă din nou peste câteva minute.")
    if body.website:
        # robotul primește același răspuns ca un om, dar nu salvăm nimic
        return {"ok": True}
    activitati = _activitatile_paginii(request, db, body.pagina)

    a = activitati.get(body.id_ora) if body.id_ora is not None else None
    sesiune = utilizator_curent(request)
    cont = asigura_cont(db, sesiune) if sesiune and sesiune.get("sub") else None
    db.add(
        Sesizare(
            creat_la=datetime.now(),
            pagina=body.pagina,
            id_ora=a["id"] if a else None,
            activitate=descrie_activitatea(a) if a else None,
            mesaj=body.mesaj,
            id_user=cont.id if cont else None,
            # un cont conectat e deja cunoscut: contactul e doar pentru vizitatori
            contact=None if cont else ((body.contact or "").strip() or None),
        )
    )
    db.commit()
    return {"ok": True}
