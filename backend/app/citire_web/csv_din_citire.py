"""Rândurile unei citiri, ca text CSV în formatul șablonului de import.

Așa citirea web trece prin exact același import ca un fișier încărcat de mână
(`importuri.csv_orar.construieste_plan`, apoi `importuri.aplica.aplica`): aceleași validări,
același arbore de formațiuni, aceleași reguli de unire.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from ..db.models import CitireRand

COLOANE = (
    "formatiune", "zi", "ore", "profesor", "materie", "tip", "frecventa", "saptamani", "semigrupa", "sala",
    "sectiune",
)


def csv_din_randuri(randuri: Iterable[CitireRand]) -> tuple[str, int]:
    """Textul CSV și câte rânduri au rămas pe dinafară fiindcă n-au materie.

    `materie` e obligatorie la import. Un rând fără ea e o citire greșită: o materie inventată
    ar intra în orar ca dată reală, deci rândul așteaptă o corectură în coada de verificare.
    Rândurile omise de admin nu intră deloc. `tinte` rămâne gol: importul o deduce din titlul
    paginii de opționale, la fel ca încărcătorul aplicației vechi.
    """
    iesire = io.StringIO()
    scriitor = csv.writer(iesire, lineterminator="\n")
    scriitor.writerow((*COLOANE, "tinte"))
    fara_materie = 0
    for r in randuri:
        if r.omis or r.fel == "tutoriat":  # tutoriatele nu sunt ore; le aplică `importuri.tutoriate`
            continue
        if not r.materie.strip():
            fara_materie += 1
            continue
        scriitor.writerow((*(getattr(r, c) for c in COLOANE), ""))
    return iesire.getvalue(), fara_materie
