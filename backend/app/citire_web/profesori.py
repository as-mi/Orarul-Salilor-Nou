"""A doua sursă: orarul profesorilor, pentru confirmare și nume întregi.

Portat din aplicația veche (`ingest/crosscheck.py`). Acolo verificarea lucra peste ORA, după
încărcare; aici lucrează peste rândurile citite, înainte de import, ca adminul să vadă rezultatul
în coada de verificare. Regulile sunt aceleași:

- un profesor marcat nesigur se completează din orarul profesorilor, când slotul îl găsește;
- o prescurtare (`Alexe B`) devine numele întreg din titlul paginii (`Alexe Bogdan`) doar când
  potrivirea e fără alternativă; prescurtările ambigue rămân cum sunt și se raportează;
- o divergență între surse se raportează, nu se rezolvă tacit în favoarea uneia.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .lexicon import Lexicon
from .nume import cheie_confuzii, potriveste, potriveste_tolerant, repara_nume
from .ocr import MotorRecunoastere, citeste_fisier
from .sali import normalizeaza_sala
from .segmentare import EroareSegmentare

#: Cheia după care legăm cele două surse: ce se poate citi la fel din amândouă. Profesorul și
#: grupa lipsesc dinadins: tocmai ele diferă între surse și le comparăm.
Cheie = tuple[str, int, int, str, str]


class RandCitit(Protocol):
    zi: str
    ore: str
    sala: str
    materie: str
    frecventa: str
    saptamani: str
    profesor: str
    nesigure: str


def _cheie(zi: str, inceput: int, sfarsit: int, sala: str | None, materie: str | None) -> Cheie:
    return (
        zi,
        inceput,
        sfarsit,
        normalizeaza_sala(sala).slug if sala else "",
        # I/l, O/0 și majusculele nu despart sursele: `OptDezvApIWeb` = `OptDezvAplWeb`
        cheie_confuzii(materie or ""),
    )


def _interval(ore: str) -> tuple[int | None, int]:
    parti = (ore or "").split("-")
    if len(parti) != 2:
        return None, 0
    try:
        return int(parti[0]), int(parti[1])
    except ValueError:
        return None, 0


def _norm(text: str | None) -> str:
    return "".join((text or "").lower().split())


@dataclass
class IndexProfesori:
    """Ce am citit din orarul profesorilor, gata de interogat."""

    #: Numele întregi, din titlurile paginilor. Sursa autoritativă.
    nume: list[str] = field(default_factory=list)
    #: cheie de slot -> profesorii care apar acolo.
    pe_slot: dict[Cheie, set[str]] = field(default_factory=lambda: defaultdict(set))
    #: cheie de slot -> (profesor, frecvență, săptămâni): o activitate împărțită pe săptămâni
    #: are același slot, dar alt om în fiecare interval.
    detalii: dict[Cheie, set[tuple[str, str, str]]] = field(default_factory=lambda: defaultdict(set))
    pagini: int = 0
    avertismente: list[str] = field(default_factory=list)

    def profesori(self, r: RandCitit) -> set[str]:
        """Profesorii activității. Când slotul e împărțit pe săptămâni, doar cei care țin exact
        săptămânile ei; dacă nu se potrivește niciunul, toți cei din slot."""
        inceput, sfarsit = _interval(r.ore)
        if inceput is None:
            return set()
        k = _cheie(r.zi, inceput, sfarsit, r.sala, r.materie)
        toti = self.pe_slot.get(k, set())
        detalii = self.detalii.get(k, set())
        if len({(f, sp) for _, f, sp in detalii}) < 2:
            return toti
        cautat = (_norm(r.frecventa), _norm(r.saptamani))
        return {n for n, f, sp in detalii if (f, sp) == cautat} or toti


def citeste_orarul_profesorilor(
    pagini: Iterable[Path],
    motor: MotorRecunoastere,
    lexicon: Lexicon,
    anunta: Callable[..., None] | None = None,
) -> IndexProfesori:
    """Segmentează și citește paginile orarului profesorilor.

    `anunta(mesaj, pas, total)` află fiecare pagină citită (al cui e orarul, câte activități).
    """
    index = IndexProfesori()
    pagini = list(pagini)
    anunta = anunta or (lambda *_: None)
    for i, cale in enumerate(pagini, 1):
        try:
            pagina = citeste_fisier(cale, motor, lexicon)
        except EroareSegmentare:
            anunta(f"pagina {i} din {len(pagini)}: fără tabel (copertă sau cuprins), sărită", i, len(pagini))
            continue  # copertă / cuprins
        index.pagini += 1
        nume = repara_nume(" ".join(pagina.titlu.split()))
        if not nume:
            index.avertismente.append(f"{cale.name}: pagină fără titlu")
            anunta(f"pagina {i} din {len(pagini)}: fără titlu, sărită", i, len(pagini))
            continue
        index.nume.append(nume)
        anunta(f"pagina {i} din {len(pagini)}: {nume} · {len(pagina.activitati)} activități", i, len(pagini))
        for a in pagina.activitati:
            inceput, sfarsit = _interval(a.ore)
            if inceput is None:
                continue
            k = _cheie(a.zi, inceput, sfarsit, a.sala, a.materie)
            index.pe_slot[k].add(nume)
            index.detalii[k].add((nume, _norm(a.frecventa), _norm(a.saptamani)))
    return index


def _fara(campuri: str, camp: str) -> str:
    return ",".join(c for c in campuri.split(",") if c and c != camp)


def _se_potriveste(al_nostru: str, gasiti: set[str]) -> bool:
    return bool(al_nostru) and any(potriveste(p.strip(), gasiti) for p in al_nostru.split("/"))


@dataclass
class RaportProfesori:
    confirmate: int = 0
    fara_pereche: int = 0
    divergente: int = 0
    completate: int = 0
    extinse: int = 0
    #: Materii/săli nesigure confirmate de a doua citire (aceeași zi, oră, sală și materie).
    materii_confirmate: int = 0
    ambigue: list[str] = field(default_factory=list)

    def ca_text(self) -> list[str]:
        total = self.confirmate + self.fara_pereche
        acoperire = f" ({self.confirmate * 100 / total:.0f}%)" if total else ""
        linii = [
            f"{self.confirmate} activități confirmate de orarul profesorilor{acoperire}, "
            f"{self.divergente} cu alt profesor acolo",
            f"{self.completate} profesori nesiguri completați, {self.extinse} nume întregite",
        ]
        if self.materii_confirmate:
            linii.append(f"{self.materii_confirmate} activități cu materia/sala confirmată de orarul profesorilor")
        if self.ambigue:
            linii.append(f"{len(self.ambigue)} prescurtări ambigue, lăsate cum sunt")
        return linii


def aplica_pe_randuri(randuri: Iterable[RandCitit], index: IndexProfesori) -> RaportProfesori:
    """Completează și întregește profesorii rândurilor citite, pe loc."""
    rap = RaportProfesori()
    intregi = sorted(set(index.nume))
    for r in randuri:
        gasiti = index.profesori(r)
        if not gasiti:
            rap.fara_pereche += 1
        else:
            rap.confirmate += 1
            # Două citiri independente (grupe și profesori) au găsit aceeași materie în aceeași
            # sală, la aceeași oră: nu mai e nimic de verificat la ele.
            nesigure = r.nesigure.split(",")
            if "materie" in nesigure or "sala" in nesigure:
                r.nesigure = _fara(_fara(r.nesigure, "materie"), "sala")
                rap.materii_confirmate += 1
            if "profesor" in r.nesigure.split(","):
                r.profesor = " / ".join(sorted(gasiti))
                r.nesigure = _fara(r.nesigure, "profesor")
                rap.completate += 1
                continue
            if not _se_potriveste(r.profesor, gasiti):
                rap.divergente += 1

        parti = [p.strip() for p in (r.profesor or "").split("/") if p.strip()]
        # Fiecare nume se întregește separat: o prescurtare ambiguă sau fără pagină (un profesor
        # din afara facultății) nu le mai ține pe loc pe celelalte din aceeași celulă.
        rezolvate: list[str] = []
        for parte in parti:
            gasit = potriveste(parte, intregi) or potriveste_tolerant(parte, intregi)
            if len(gasit) > 1:
                rap.ambigue.append(f"{parte!r} -> {gasit}")
            rezolvate.append(gasit[0] if len(gasit) == 1 else parte)
        nou = " / ".join(rezolvate)
        if rezolvate and nou != r.profesor:
            r.profesor = nou
            rap.extinse += 1
    rap.ambigue = sorted(set(rap.ambigue))
    return rap
