"""Variantele de rezervă ale fiecărui tutoriat și sălile libere ale unui set de ședințe.

O variantă de rezervă e un alt slot în care toți tutorii tutoriatului pot (fără „Nu pot”, fără
ore și fără o altă ședință care se suprapune) și care mai are, în fiecare oră a lui, o sală liberă
de tipul cerut. Întâi vin cele
care nu strică nimic (grupele acoperite rămân acoperite); când nu sunt destule, completează cele
care pierd cât mai puține grupe, cu grupele pierdute numite. Între ele, ordinea e aceeași
penalizare ca a solverului (ora târzie, studenții cu oră, „Nu prefer”)."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .planificare import Instanta, Pozitie, Sali, Sedinta, Slot, cost_tutoriat, tip_sala, tutoriate

NR_REZERVE = 2


@dataclass(frozen=True)
class Rezerva:
    zi: str
    slot: int
    #: Grupele care ar pierde accesul la materie dacă tutoriatul se mută aici (gol = niciuna).
    grupe_pierdute: tuple[str, ...] = ()


@dataclass(frozen=True)
class TutoriatPropus:
    id_pozitie: int
    zi: str
    slot: int
    tutori: tuple[int, ...]
    tip_sala: str
    rezerve: tuple[Rezerva, ...]


def ocupare_sali(inst: Instanta, sedinte: list[Sedinta]) -> dict[Slot, tuple[int, int]]:
    """Pe oră (zi, ora de început): câte tutoriate sunt în desfășurare și câte cer laborator."""
    pozitii = {p.id: p for p in inst.pozitii}
    toate: Counter[Slot] = Counter()
    lab: Counter[Slot] = Counter()
    for (pid, z, s), ts in tutoriate(sedinte).items():
        cu_lab = tip_sala(pozitii.get(pid), ts) == "laborator"
        for h in inst.ore(s):
            toate[(z, h)] += 1
            lab[(z, h)] += int(cu_lab)
    return {k: (toate[k], lab[k]) for k in toate}


def incape(sali: Sali, toate: int, lab: int) -> bool:
    return lab <= sali.laborator and toate <= sali.seminar + sali.laborator


def sloturi_fara_sala(inst: Instanta, sedinte: list[Sedinta]) -> list[tuple[Slot, str]]:
    """Orele în care tutoriatele nu mai încap în sălile libere, cu motivul."""
    if inst.sali is None:
        return []
    rez = []
    for slot, (toate, lab) in sorted(ocupare_sali(inst, sedinte).items()):
        libere = inst.sali.get(slot, Sali(0, 0))
        if lab > libere.laborator:
            rez.append((slot, f"{lab} tutoriate cer laborator, dar sunt libere doar {libere.laborator}"))
        elif toate > libere.seminar + libere.laborator:
            rez.append((slot, f"{toate} tutoriate, dar sunt libere doar {libere.seminar + libere.laborator} săli"))
    return rez


def _poate(inst: Instanta, tutori: tuple[int, ...], slot: Slot, alte: set[tuple[int, str, int]]) -> bool:
    """`alte` = orele (tutor, zi, oră) ocupate de celelalte ședințe."""
    z, s = slot
    for tid in tutori:
        t = inst.tutori.get(tid)
        if t is None or slot in t.nu_pot or slot in t.ocupat or any((tid, z, h) in alte for h in inst.ore(s)):
            return False
    return True


def _acoperite(p: Pozitie, sloturi: set[Slot]) -> set[str]:
    return {g.nume for g in p.grupe if sloturi - g.ocupat}


def _variante(inst: Instanta, p: Pozitie, cheie: tuple[int, str, int], tutori: tuple[int, ...],
              sedinte: list[Sedinta], ocupare: dict[Slot, tuple[int, int]]) -> tuple[Rezerva, ...]:
    _, zi, slot = cheie
    ale_pozitiei = {(x.zi, x.slot) for x in sedinte if x.id_pozitie == p.id}
    restul = ale_pozitiei - {(zi, slot)}
    alte = {(x.id_tutor, x.zi, h) for x in sedinte if (x.id_pozitie, x.zi, x.slot) != cheie for h in inst.ore(x.slot)}
    acum = _acoperite(p, ale_pozitiei)
    lab = tip_sala(p, list(tutori)) == "laborator"
    # ocuparea sălilor fără tutoriatul mutat (slotul nou se poate suprapune cu cel vechi)
    ocupare = dict(ocupare)
    for h in inst.ore(slot):
        toate, cu_lab = ocupare.get((zi, h), (1, int(lab)))
        ocupare[(zi, h)] = (toate - 1, cu_lab - int(lab))
    candidati = []
    for z in inst.zile:
        for s in inst.sloturi:
            nou = (z, s)
            if nou in ale_pozitiei or not _poate(inst, tutori, nou, alte):
                continue
            pierdute = tuple(sorted(acum - _acoperite(p, restul | {nou})))
            if inst.sali is not None and not all(
                incape(inst.sali.get((z, h), Sali(0, 0)), ocupare.get((z, h), (0, 0))[0] + 1,
                       ocupare.get((z, h), (0, 0))[1] + int(lab))
                for h in inst.ore(s)
            ):
                continue
            nu_prefer = sum(1 for tid in tutori if nou in inst.tutori[tid].nu_prefer)
            cost = cost_tutoriat(inst, p, z, s) + inst.ponderi.nu_prefer * nu_prefer
            candidati.append((len(pierdute), cost, inst.zile.index(z), s, Rezerva(z, s, pierdute)))
    return tuple(c[4] for c in sorted(candidati, key=lambda c: c[:4])[:NR_REZERVE])


def propune(inst: Instanta, sedinte: list[Sedinta]) -> list[TutoriatPropus]:
    """Tutoriatele unui set de ședințe, cu tipul sălii și 1–2 variante de rezervă fiecare."""
    pozitii = {p.id: p for p in inst.pozitii}
    ocupare = ocupare_sali(inst, sedinte)
    rez = []
    for cheie, ts in sorted(tutoriate(sedinte).items(), key=lambda kv: (kv[0][0], _ordine(inst, kv[0][1]), kv[0][2])):
        p = pozitii.get(cheie[0])
        tutori = tuple(ts)
        rezerve = _variante(inst, p, cheie, tutori, sedinte, ocupare) if p is not None else ()
        rez.append(TutoriatPropus(cheie[0], cheie[1], cheie[2], tutori, tip_sala(p, ts), rezerve))
    return rez


def _ordine(inst: Instanta, zi: str) -> int:
    return inst.zile.index(zi) if zi in inst.zile else len(inst.zile)
