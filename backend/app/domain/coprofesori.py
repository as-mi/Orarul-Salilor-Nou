"""Mai mulți profesori la aceeași activitate: „Popescu I / Ionescu M” în orar, sau „primele 7
săptămâni Popescu, apoi Ionescu”.

Convenția din bază: titularul e în coloana ID_PROFESOR, ceilalți în tabelele *_PROFESOR, fiecare
cu SAPTAMANI opțional. Un profesor cu săptămâni predă doar atunci și îl eliberează pe titular în
acele săptămâni; unul fără săptămâni predă împreună cu titularul (sunt ocupați amândoi)."""
from __future__ import annotations

import re

from .saptamani import parse_interval_saptamani

_RE_SAPT = re.compile(r"^(?P<nume>.*?)\s*[\(\[]\s*(?P<sapt>(?:sapt\.?\s*)?[\d\s,+\-]+)\s*[\)\]]\s*$", re.IGNORECASE)


def text_saptamani(text: str | None) -> str | None:
    """Forma canonică „sapt 1-7” din „1-7”, „sapt. 1-7”, „1-7, 9”; None pentru gol.
    ValueError dacă textul nu e un interval de săptămâni."""
    if text is None or not text.strip():
        return None
    corp = re.sub(r"^\s*sapt\.?\s*", "", text.strip(), flags=re.IGNORECASE)
    corp = re.sub(r"\s+", "", corp)
    if parse_interval_saptamani(f"sapt {corp}") is None:
        raise ValueError(f"săptămâni neinterpretabile: „{text}” (de exemplu 1-7 sau 8-14)")
    return f"sapt {corp}"


def separa_nume(text: str | None) -> list[tuple[str, str | None]]:
    """„A / B (sapt 8-14)” → [("A", None), ("B", "sapt 8-14")]. Bucățile goale dispar."""
    rez: list[tuple[str, str | None]] = []
    for bucata in (text or "").split("/"):
        bucata = " ".join(bucata.split())
        if not bucata:
            continue
        sapt = None
        if m := _RE_SAPT.match(bucata):
            try:
                sapt = text_saptamani(m.group("sapt"))
                bucata = m.group("nume").strip()
            except ValueError:
                sapt = None
        if bucata and all(bucata != n for n, _s in rez):
            rez.append((bucata, sapt))
    return rez


def masti_echipa(
    masca: frozenset[int], titular: int | None, altii: list[tuple[int, str | None]]
) -> tuple[tuple[int, frozenset[int]], ...]:
    """Săptămânile fiecărui profesor (incluse în `masca`); gol = doar titularul pe toată masca."""
    if not altii:
        return ()
    rez: list[tuple[int, frozenset[int]]] = []
    luate: set[int] = set()
    for pid, sapt in altii:
        if pid == titular:
            continue
        m = parse_interval_saptamani(sapt) if sapt else None
        m = frozenset(masca & m) if m is not None else masca
        if sapt:
            luate |= m
        if m:
            rez.append((pid, m))
    if titular is not None:
        rest = frozenset(masca - luate)
        if rest:
            rez.insert(0, (titular, rest))
    return tuple(rez)
