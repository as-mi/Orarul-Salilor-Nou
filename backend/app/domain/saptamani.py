"""Numerotarea săptămânilor academice și „se ține activitatea în săptămâna asta?”.

Trei noțiuni diferite: PERIOADA (containerul orarului), structura anului (calendarul:
didactică, vacanțe, sesiuni...) și ancorele (corespondențe publicate săptămână → număr,
folosite doar când structura lipsește).

Numerotarea, pe fiecare semestru separat:
1. contează doar perioadele didactice care nu sunt doar pentru anii terminali;
2. fiecare săptămână calendaristică (luni-duminică) cu zile didactice primește următorul număr;
   vacanțele nu avansează numărătoarea;
3. dacă semestrul începe la mijlocul săptămânii, o săptămână ulterioară care conține exact
   zilele lucrătoare lipsă e tot săptămâna 1 și nu avansează numărătoarea;
4. o perioadă didactică cu SAPTAMANA explicită dă acel număr zilelor ei, fără să avanseze;
5. paritatea e derivată: impar = SI, par = SP;
6. o zi fără săptămână academică nu primește un număr inventat.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum

from ..db.vocabular import FELURI_PERIOADA, SAPTAMANI_PE_SEMESTRU
from .an_universitar import an_universitar_al


class Paritate(StrEnum):
    IMPARA = "SI"
    PARA = "SP"

    @classmethod
    def din_numar(cls, numar: int) -> Paritate:
        return cls.IMPARA if numar % 2 else cls.PARA


@dataclass(frozen=True)
class PerioadaAn:
    """O perioadă din structura anului (un rând STRUCTURA_AN, fără bază de date)."""

    fel: str
    inceput: date
    sfarsit: date
    semestru: int | None = None
    nume: str = ""
    saptamana: int | None = None
    an: str = ""
    pentru: str = "toti"

    @property
    def generala(self) -> bool:
        """Perioadele doar pentru anii terminali apar în calendar, dar nu conduc numerotarea."""
        return self.pentru != "terminali"

    def contine(self, zi: date) -> bool:
        return self.inceput <= zi <= self.sfarsit


def _zile(a: date, b: date):
    zi = a
    while zi <= b:
        yield zi
        zi += timedelta(days=1)


def numeroteaza(perioade: list[PerioadaAn]) -> dict[date, int]:
    """Numărul săptămânii academice pentru fiecare zi didactică (vezi docstring-ul modulului)."""
    rezultat: dict[date, int] = {}
    didactice = [p for p in perioade if p.generala and p.fel == "didactica"]
    for semestru in sorted({p.semestru for p in didactice}, key=lambda s: (s is None, s)):
        saptamani: dict[tuple[int, int], set[date]] = {}
        for p in (p for p in didactice if p.semestru == semestru):
            for zi in _zile(p.inceput, p.sfarsit):
                if p.saptamana is not None:
                    rezultat[zi] = p.saptamana
                else:
                    saptamani.setdefault(zi.isocalendar()[:2], set()).add(zi)
        ordonate = [saptamani[k] for k in sorted(saptamani)]
        if not ordonate:
            continue

        def lucratoare(zile: set[date]) -> set[int]:
            return {d.weekday() for d in zile if d.weekday() < 5}

        lipsa = set(range(5)) - lucratoare(ordonate[0])
        completare = next(
            (i for i, z in enumerate(ordonate[1:], 1) if lipsa and lucratoare(z) == lipsa), None
        )
        numar = 0
        for i, zile in enumerate(ordonate):
            if i == completare:
                rezultat.update(dict.fromkeys(zile, 1))
                continue
            numar += 1
            rezultat.update(dict.fromkeys(zile, numar))
    return rezultat


#: Ce trebuie să aibă structura unui an ca să fie configurată: (fel, semestru sau None, etichetă).
CERUTE = (
    ("didactica", 1, "activitatea didactică din semestrul 1"),
    ("didactica", 2, "activitatea didactică din semestrul 2"),
    ("vacanta", None, "cel puțin o vacanță"),
    ("sesiune", None, "sesiunea"),
    ("restante", None, "sesiunea de restanțe"),
    ("licenta", None, "perioada de licență"),
)


def ce_lipseste(perioade: list[PerioadaAn]) -> list[str]:
    """Ce lipsește din structura unui an, în cuvinte; listă goală = configurată."""
    return [
        eticheta
        for fel, semestru, eticheta in CERUTE
        if not any(
            p.fel == fel and (semestru is None or p.semestru == semestru) and p.generala
            for p in perioade
        )
    ]


@dataclass(frozen=True)
class SaptamanaCalculata:
    """O săptămână academică dintr-un semestru, pentru afișare."""

    semestru: int | None
    numar: int
    paritate: Paritate
    #: Intervalele calendaristice (început, sfârșit); săptămâna 1 poate avea două.
    intervale: tuple[tuple[date, date], ...]
    zile: int


def saptamani_pe_semestre(perioade: list[PerioadaAn]) -> list[SaptamanaCalculata]:
    """Săptămânile rezultate, grupate pe semestru și număr, cu intervalele lor."""
    zile = numeroteaza(perioade)
    semestru_zilei: dict[date, int | None] = {}
    for p in perioade:
        if p.fel == "didactica" and p.generala:
            for zi in _zile(p.inceput, p.sfarsit):
                semestru_zilei[zi] = p.semestru
    grupe: dict[tuple[int | None, int], list[date]] = {}
    for zi, nr in zile.items():
        grupe.setdefault((semestru_zilei.get(zi), nr), []).append(zi)
    rezultat = []
    for (sem, nr), lista in sorted(grupe.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1])):
        lista.sort()
        intervale: list[tuple[date, date]] = []
        for zi in lista:
            if intervale and (zi - intervale[-1][1]).days == 1:
                intervale[-1] = (intervale[-1][0], zi)
            else:
                intervale.append((zi, zi))
        rezultat.append(
            SaptamanaCalculata(sem, nr, Paritate.din_numar(nr), tuple(intervale), len(lista))
        )
    return rezultat


@dataclass(frozen=True)
class AncoraSaptamana:
    inceput: date
    numar: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "inceput", _luni(self.inceput))


@dataclass(frozen=True)
class Saptamana:
    numar: int
    paritate: Paritate
    #: False când numărul e extrapolat dincolo de ancore.
    exact: bool


def _luni(d: date) -> date:
    return d - timedelta(days=d.weekday())


@dataclass
class CalendarAcademic:
    """Traduce o dată în săptămână academică. Structura are întâietate; ancorele sunt rezerva."""

    perioade: list[PerioadaAn] = field(default_factory=list)
    ancore: list[AncoraSaptamana] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.ancore = sorted(self.ancore, key=lambda a: a.inceput)
        self._zile = numeroteaza(self.perioade)
        ani: dict[str, list[PerioadaAn]] = {}
        for p in self.perioade:
            ani.setdefault(p.an or an_universitar_al(p.inceput), []).append(p)
        # doar anii configurați complet au întâietate față de ancore
        self._acoperite = [
            (min(p.inceput for p in ps), max(p.sfarsit for p in ps))
            for ps in ani.values()
            if not ce_lipseste(ps)
        ]

    def din_structura(self, zi: date) -> bool:
        return any(a <= zi <= b for a, b in self._acoperite)

    def perioada(self, zi: date) -> PerioadaAn | None:
        """Perioada generală în care cade ziua; la suprapuneri câștigă cea mai anume
        (zi liberă, apoi vacanță/sesiune, apoi activitate didactică)."""
        potrivite = [p for p in self.perioade if p.contine(zi) and p.generala]
        return min(potrivite, key=lambda p: (p.fel != "liber", p.fel == "didactica"), default=None)

    def saptamana(self, zi: date) -> Saptamana | None:
        """None = necunoscut (vacanță, sesiune, în afara semestrului sau ancore insuficiente)."""
        if self.din_structura(zi):
            nr = self._zile.get(zi)
            return None if nr is None else Saptamana(nr, Paritate.din_numar(nr), exact=True)
        if not self.ancore:
            return None
        luni = _luni(zi)
        for a in self.ancore:
            if a.inceput == luni:
                return self._valid(a.numar, exact=True)
        for a, b in zip(self.ancore, self.ancore[1:], strict=False):
            if a.inceput < luni < b.inceput:
                # interpolare doar când diferența calendaristică e egală cu cea academică
                if (b.inceput - a.inceput).days // 7 == b.numar - a.numar:
                    return self._valid(a.numar + (luni - a.inceput).days // 7, exact=True)
                return None
        apropiata = min(self.ancore, key=lambda a: abs((luni - a.inceput).days))
        return self._valid(apropiata.numar + (luni - apropiata.inceput).days // 7, exact=False)

    @staticmethod
    def _valid(numar: int, *, exact: bool) -> Saptamana | None:
        if not 1 <= numar <= SAPTAMANI_PE_SEMESTRU:
            return None
        return Saptamana(numar, Paritate.din_numar(numar), exact=exact)


_RE_ACADEMICE = re.compile(r"^\s*sapt\.?\s*(?P<corp>[\d\s,+\-]+)\s*$", re.IGNORECASE)


def parse_interval_saptamani(text: str | None) -> set[int] | None:
    """Mulțimea săptămânilor academice din „sapt 1-7”, „sapt 2”, „sapt 8-14”.

    None = neinterpretabil (gol, text liber sau forme calendaristice ca „s23”, „s20+21”):
    activitatea se afișează, ca să nu ascundem din greșeală ore reale."""
    if not text or not text.strip():
        return None
    m = _RE_ACADEMICE.match(text)
    if not m:
        return None
    numere: set[int] = set()
    for bucata in re.split(r"[,+]", m.group("corp")):
        bucata = bucata.strip()
        if not bucata:
            continue
        if iv := re.fullmatch(r"(\d{1,2})\s*-\s*(\d{1,2})", bucata):
            a, b = int(iv.group(1)), int(iv.group(2))
            if not 1 <= a <= b <= SAPTAMANI_PE_SEMESTRU:
                return None
            numere.update(range(a, b + 1))
        elif bucata.isdigit() and 1 <= int(bucata) <= SAPTAMANI_PE_SEMESTRU:
            numere.add(int(bucata))
        else:
            return None
    return numere or None


def se_tine(frecventa: str | None, saptamani: str | None, saptamana: Saptamana | None) -> bool:
    """Se ține activitatea în săptămâna dată? Fără săptămână cunoscută: da (afișare conservatoare)."""
    if saptamana is None:
        return True
    if frecventa and frecventa != saptamana.paritate.value:
        return False
    multime = parse_interval_saptamani(saptamani)
    return multime is None or saptamana.numar in multime


__all__ = [
    "FELURI_PERIOADA",
    "AncoraSaptamana",
    "CalendarAcademic",
    "Paritate",
    "PerioadaAn",
    "Saptamana",
    "SaptamanaCalculata",
    "ce_lipseste",
    "numeroteaza",
    "parse_interval_saptamani",
    "saptamani_pe_semestre",
    "se_tine",
]
