"""Anul universitar: forma „YYYY-YYYY”, începe pe 30 septembrie."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_RE_AN = re.compile(r"^(\d{4})-(\d{4})$")


def an_universitar_al(zi: date) -> str:
    """De pe 30 septembrie o dată aparține anului nou; înainte, anului precedent."""
    inceput = zi.year if (zi.month, zi.day) >= (9, 30) else zi.year - 1
    return f"{inceput}-{inceput + 1}"


def valideaza_an(an: str) -> int:
    """Primul an calendaristic, sau ValueError dacă forma nu e „YYYY-YYYY” consecutiv."""
    m = _RE_AN.match((an or "").strip())
    if not m or int(m.group(2)) != int(m.group(1)) + 1:
        raise ValueError(f"anul universitar trebuie să fie de forma 2025-2026, nu „{an}”")
    return int(m.group(1))


def limite_an(an: str) -> tuple[date, date]:
    """Perioadele unui an cad între 1 septembrie al primului an și 30 septembrie al celui următor."""
    y = valideaza_an(an)
    return date(y, 9, 1), date(y + 1, 9, 30)


def termen_structura(an: str) -> date:
    """Structura anului trebuie completată până pe 30 septembrie al primului an."""
    return date(valideaza_an(an), 9, 30)


@dataclass(frozen=True)
class StareTermen:
    an: str
    termen: date
    configurat: bool
    zile_ramase: int  # negativ = termen depășit

    @property
    def stare(self) -> str:
        if self.configurat:
            return "ok"
        return "de_completat" if self.zile_ramase >= 0 else "intarziat"


def ani_de_urmarit(azi: date) -> list[str]:
    """Anii a căror structură contează azi: anul în curs și, din ianuarie până în septembrie,
    anul care începe în toamnă (al cărui termen e 30 septembrie anul acesta)."""
    curent = an_universitar_al(azi)
    urmator = f"{azi.year}-{azi.year + 1}"
    return [curent] if urmator == curent else [curent, urmator]


def stare_termen(an: str, azi: date, configurat: bool) -> StareTermen:
    termen = termen_structura(an)
    return StareTermen(an=an, termen=termen, configurat=configurat, zile_ramase=(termen - azi).days)
