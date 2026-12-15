"""Repararea titlurilor de pagină citite cu OCR (portat din `domain/hierarchy.py`, `curata_titlu`).

Confuziile de glife cad exact pe părțile care duc ierarhia (`an Ill`, `4O3`, `CTl`, `Serile`), iar
importul aplicației noi le-ar citi ca formațiuni necunoscute.
"""
from __future__ import annotations

import re

SPECIALIZARI: dict[str, str] = {
    "MATE": "MATE",
    "MATEMATICA": "MATE",
    "MATE APL": "MATE-APL",
    "MATE APLICATE": "MATE-APL",
    "MATEMATICA APLICATA": "MATE-APL",
    "MATE-INFO": "MATE-INFO",
    "MATE INFO": "MATE-INFO",
    "MATEMATICA-INFORMATICA": "MATE-INFO",
    "INFO": "INFO",
    "INFORMATICA": "INFO",
    "CTI": "CTI",
}

_RE_ROMAN_STRICAT = re.compile(r"\b(?=[IVXl]{2,})[IVXl]+\b")
_RE_NUMAR_STRICAT = re.compile(r"\b(?=\d*[O]\d)[\dO]{3}\b")


#: Cuvintele din care sunt facute numele de specializare (MATE, INFO, APL, ...).
_CUVINTE_SPECIALIZARE = {w for alias in SPECIALIZARI for w in re.findall(r"[A-Z]+", alias)}


def _repara_specializare(m: re.Match[str]) -> str:
    """`CTl` -> `CTI`, `Mate-lnfo` -> `Mate-Info`, dar numai daca rezultatul e un cuvant
    de specializare cunoscut."""
    token = m.group(0)
    if token.upper() in _CUVINTE_SPECIALIZARE or "l" not in token:
        return token
    reparat = token.replace("l", "I")
    return reparat if reparat.upper() in _CUVINTE_SPECIALIZARE else token


def curata_titlu(titlu: str) -> str:
    """Repara confuziile de glife dintr-un titlu citit cu OCR."""
    raw = re.sub(r"\s+", " ", (titlu or "").strip())
    raw = _RE_ROMAN_STRICAT.sub(lambda m: m.group(0).replace("l", "I"), raw)
    raw = _RE_NUMAR_STRICAT.sub(lambda m: m.group(0).replace("O", "0"), raw)
    # Codurile de specializare sunt o lista inchisa, deci `CTl` se repara fara risc.
    raw = re.sub(r"\b[A-Za-z]{2,4}\b", _repara_specializare, raw)
    # `Seriile` iese des `Serile`: nu e confuzie de glif, ci o litera pierduta intre doi `i`.
    return re.sub(r"\bSeri+le\b", "Seriile", raw, flags=re.IGNORECASE)
