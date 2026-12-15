"""Trecerea grupei salvate a unui student de la un an universitar la următorul.

Numele grupelor codifică anul de studiu în prima cifră, iar ultimele două cifre rămân aceleași
de la un an la altul: Grupa 144 (anul 1) → Grupa 244 (anul 2), Master 401 → Master 501.
Propunerea e doar o sugestie: studentul o confirmă (poate a repetat anul sau și-a schimbat grupa)."""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Protocol


class GrupaLike(Protocol):
    nume: str
    specializare: str | None
    an_studiu: int | None


def _familie(g: GrupaLike) -> str:
    """Primul cuvânt din nume: „grupa” (licență) sau „master”. Desparte Grupa 201 de Master 501."""
    return g.nume.split(maxsplit=1)[0].lower() if g.nume.strip() else ""


def _numar(g: GrupaLike) -> int | None:
    m = re.search(r"\d+", g.nume)
    return int(m.group()) if m else None


def propune_transfer[G: GrupaLike](veche: G, candidate: Sequence[G]) -> G | None:
    """Grupa din anul următor care continuă `veche`, sau None dacă nu se poate spune sigur
    (an terminal, mai multe variante egale)."""
    if veche.an_studiu is None:
        return None
    urmatoare = [
        c for c in candidate
        if c.specializare == veche.specializare and c.an_studiu == veche.an_studiu + 1 and _familie(c) == _familie(veche)
    ]
    n = _numar(veche)
    if n is not None:
        aceleasi_cifre = [c for c in urmatoare if (m := _numar(c)) is not None and m % 100 == n % 100]
        if aceleasi_cifre:
            return aceleasi_cifre[0] if len(aceleasi_cifre) == 1 else None
    return urmatoare[0] if len(urmatoare) == 1 else None
