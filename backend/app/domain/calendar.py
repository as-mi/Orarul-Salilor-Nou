"""Reguli pure pentru Calendarul ASMI și rezervările de săli (fără baza de date)."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, time
from typing import Protocol


class RezervareLike(Protocol):
    data: date
    ora_inceput: time
    ora_sfarsit: time
    repeta_pana: date | None


def rezervare_in_ziua(r: RezervareLike, zi: date) -> bool:
    """Rezervarea se ține în ziua dată: chiar data ei, sau (repetată) aceeași zi a săptămânii
    între data ei și `repeta_pana` inclusiv."""
    if r.repeta_pana is None:
        return zi == r.data
    return r.data <= zi <= r.repeta_pana and zi.weekday() == r.data.weekday()


def rezervare_acopera(r: RezervareLike, zi: date, de_la: time, pana_la: time) -> bool:
    """Rezervarea ocupă sala într-o parte din intervalul [de_la, pana_la) al zilei."""
    return rezervare_in_ziua(r, zi) and r.ora_inceput < pana_la and r.ora_sfarsit > de_la


def se_suprapun(a: RezervareLike, b: RezervareLike) -> bool:
    """Două rezervări ale aceleiași săli se ciocnesc într-o zi și un interval comun."""
    if not (a.ora_inceput < b.ora_sfarsit and b.ora_inceput < a.ora_sfarsit):
        return False
    a_fin, b_fin = a.repeta_pana or a.data, b.repeta_pana or b.data
    if a_fin < b.data or b_fin < a.data:
        return False
    if a.repeta_pana is None:
        return rezervare_in_ziua(b, a.data)
    if b.repeta_pana is None:
        return rezervare_in_ziua(a, b.data)
    return a.data.weekday() == b.data.weekday()


@dataclass(frozen=True)
class Profil:
    """Ce știm despre cine se uită la calendar."""

    logat: bool = False
    admin: bool = False
    roluri: frozenset[str] = field(default_factory=frozenset)
    #: Din grupa salvată în „Orarul meu”: „licenta” / „master”, anul de studiu, dacă e an terminal.
    nivel: str | None = None
    an_studiu: int | None = None
    terminal: bool = False


@dataclass(frozen=True)
class Public:
    tip: str
    valoare: str = ""


def vede(public: bool, publicuri: Iterable[Public], p: Profil) -> bool:
    """Un eveniment public îl vede oricine; unul privat, adminii și cei care se potrivesc
    cu cel puțin unul dintre publicurile lui."""
    if public or p.admin:
        return True
    if not p.logat:
        return False
    for x in publicuri:
        if x.tip == "conectati":
            return True
        if x.tip == "rol" and x.valoare in p.roluri:
            return True
        if x.tip == "terminal" and p.terminal:
            return True
        if x.tip == "an" and p.nivel and p.an_studiu is not None and x.valoare == f"{p.nivel}:{p.an_studiu}":
            return True
    return False
