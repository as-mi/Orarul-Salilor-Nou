"""Slug determinist: litere mici fără diacritice, caracterele nealfanumerice devin cratime;
la coliziune se adaugă -2, -3 și așa mai departe."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable


def fara_diacritice(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fara_diacritice(text).lower()).strip("-") or "x"


def slug_unic(text: str, ocupat: Callable[[str], bool], max_len: int = 180) -> str:
    """Primul slug liber: `baza`, apoi `baza-2`, `baza-3`..."""
    baza = slugify(text)[: max_len - 4].rstrip("-") or "x"
    slug, n = baza, 1
    while ocupat(slug):
        n += 1
        slug = f"{baza}-{n}"
    return slug
