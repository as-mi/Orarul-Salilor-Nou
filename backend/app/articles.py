"""Ultimele articole de pe asmi.ro, aduse periodic și ținute în memorie.

Cache-ul se reîmprospătează după `TTL` secunde (implicit o oră), deci site-ul ASMI nu e
interogat la fiecare cerere, dar datele rămân proaspete. Orice eșec (rețea, structură
schimbată) întoarce ultimul cache bun — nu e o eroare, doar lipsește conținutul.
"""
from __future__ import annotations

import logging
import os
import threading
import time

import httpx

log = logging.getLogger(__name__)

URL_ARTICOLE = "https://asmi.ro/Articole"
#: Cât de des re-citim pagina (secunde). Configurabil pentru „update constant”.
TTL = int(os.getenv("ORAR_ARTICOLE_TTL", "3600") or 3600)

_lock = threading.Lock()
_cache: dict = {"data": [], "la": 0.0}


def _parseaza(html: str, numar: int = 3) -> list[dict]:
    """Primele `numar` articole distincte: titlu + url. Cele mai noi sunt primele pe pagină."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    articole: list[dict] = []
    vazute: set[str] = set()
    for a in soup.select('a[href^="/Articole/"]'):
        slug = (a.get("href") or "").removeprefix("/Articole/").strip("/")
        if not slug or slug in vazute:
            continue
        titlu = ""
        if (el := a.find(["h1", "h2", "h3", "h4", "h5", "h6"])) is not None:
            titlu = el.get_text(" ", strip=True)
        if not titlu and (img := a.find("img")) is not None:
            titlu = (img.get("alt") or "").strip()
        if not titlu:
            titlu = a.get_text(" ", strip=True)
        if titlu:
            vazute.add(slug)
            articole.append({"titlu": titlu, "url": f"https://asmi.ro/Articole/{slug}"})
            if len(articole) >= numar:
                break
    return articole


def articole() -> list[dict]:
    """Ultimele articole (max 3) din cache, re-citite după TTL."""
    with _lock:
        if _cache["la"] and time.monotonic() - _cache["la"] < TTL:
            return _cache["data"]
    try:
        r = httpx.get(URL_ARTICOLE, timeout=15, follow_redirects=True)
        r.raise_for_status()
        data = _parseaza(r.text)
    except Exception as e:  # noqa: BLE001 — footerul nu trebuie să cadă niciodată
        log.warning("nu am putut citi articolele de pe asmi.ro: %s", e)
        with _lock:
            return _cache["data"]
    with _lock:
        _cache["data"] = data
        _cache["la"] = time.monotonic()
    return data
