"""Ședințele concrete ale unui tutoriat săptămânal, după excepții (anulări și mutări punctuale).

Pur: primește zilele didactice ale semestrului și excepțiile; folosit de „Tutoriatele mele”
(următoarea ședință) și de exportul în calendar (o dată anulată lipsește, una mutată apare
la noua dată și oră)."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time


@dataclass(frozen=True)
class ExceptieSedinta:
    data: date
    fel: str  # anulat | mutat
    data_noua: date | None = None
    inceput_nou: time | None = None
    sfarsit_nou: time | None = None
    sala_noua: str | None = None


@dataclass(frozen=True)
class SedintaConcreta:
    data: date
    inceput: time
    sfarsit: time
    sala: str | None
    #: data inițială, dacă ședința a fost mutată
    mutata_de_la: date | None = None


def sedinte(
    zile: Iterable[date], zi_saptamana: int, inceput: time, sfarsit: time, sala: str | None,
    exceptii: Iterable[ExceptieSedinta] = (),
) -> list[SedintaConcreta]:
    """Ședințele din zilele date care cad în ziua săptămânii tutoriatului, cu excepțiile aplicate."""
    pe_data = {e.data: e for e in exceptii}
    rez = []
    for zi in zile:
        if zi.weekday() != zi_saptamana:
            continue
        e = pe_data.get(zi)
        if e is None:
            rez.append(SedintaConcreta(zi, inceput, sfarsit, sala))
        elif e.fel == "mutat" and e.data_noua is not None:
            rez.append(SedintaConcreta(
                e.data_noua, e.inceput_nou or inceput, e.sfarsit_nou or sfarsit, e.sala_noua or sala, mutata_de_la=zi,
            ))
    return sorted(rez, key=lambda s: (s.data, s.inceput))


def urmatoarea(lista: Iterable[SedintaConcreta], acum: datetime) -> SedintaConcreta | None:
    """Prima ședință care nu s-a terminat încă."""
    return next((s for s in sorted(lista, key=lambda s: (s.data, s.inceput))
                 if datetime.combine(s.data, s.sfarsit) > acum), None)
