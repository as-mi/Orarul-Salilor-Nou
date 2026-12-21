"""Planificarea tutoriatelor cu OR-Tools CP-SAT (pe tiparul `app/generator/model.py`).

Date pure (fără bază de date): `Instanta` → `planifica()` → `Rezultat`. Încărcarea din bază e în
`date.py`, rularea asincronă în `worker.py`.

Variabile: x[poziție, tutor, zi, slot] (slot = ora de început a unui interval de 2 ore). Tutorii
unei poziții sunt candidații (aplicanții acceptați pe materie): repartiția o face solverul.

Constrângeri hard:
- fiecare poziție primește exact `nr_tutoriate` ședințe, cel mult una pe slot;
- tutorii alocați de mână (`obligatorii`) țin măcar o ședință a poziției;
- fiecare grupă țintă poate ajunge la cel puțin un tutoriat al fiecărei materii;
- un tutor nu e în două locuri deodată;
- nimic pe „Nu pot” și nimic peste orele obligatorii ale tutorului (orarul grupei lui);
- ședințele fixate de responsabil rămân unde sunt.

Penalizări (minimizate): „Nu prefer”, orele târzii, mai multe ședințe în aceeași zi pentru
același tutor, ședințele în plus ale aceluiași tutor (munca se împarte), suprapunerea cu orele
grupelor țintă (ponderată după numărul de studenți) și grupele care n-au un tutoriat ținut de un
tutore din seria lor (Seria 23 → Seria 13). Preferința de serie e cea mai ușoară: se renunță la
ea înainte să rămână studenți fără tutoriat.

Acoperirea (#30): o grupă țintă e acoperită pentru o poziție dacă măcar o ședință a poziției nu
se suprapune cu orele ei; suma ponderată (NR_STUDENTI) a grupelor acoperite trebuie să atingă
pragul poziției și fiecare grupă e acoperită (hard). Fără soluție, o a doua rulare maximizează
acoperirea și raportează, pe fiecare materie, procentul maxim posibil și grupele care nu încap.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

Slot = tuple[str, int]


@dataclass(frozen=True)
class Ponderi:
    nu_prefer: int = 20
    ora_tarzie: int = 5
    zi_aglomerata: int = 8
    #: Pe student al unei grupe țintă care are oră în slotul ședinței.
    conflict_student: int = 1
    #: Orele de la care o ședință e „târzie”.
    de_la_ora_tarzie: int = 18
    #: Pe grupă țintă fără un tutoriat ținut de un tutore din seria ei.
    serie_diferita: int = 6
    #: Pe fiecare ședință a unui tutor peste prima (în toată campania).
    sedinta_in_plus: int = 4


@dataclass(frozen=True)
class GrupaTinta:
    id: int
    nume: str
    #: NR_STUDENTI, cu 1 când lipsește.
    studenti: int
    ocupat: frozenset[Slot] = frozenset()
    #: Cheia seriei („INFO|3” pentru Seria 13), comparată cu a tutorului.
    serie: str | None = None


@dataclass(frozen=True)
class Pozitie:
    id: int
    materie: str
    nr_tutoriate: int
    tutori: tuple[int, ...]
    grupe: tuple[GrupaTinta, ...] = ()
    #: Pragul de acoperire (procente); None = fără constrângere de acoperire.
    prag: int | None = None
    #: Tutorii alocați de mână: țin măcar o ședință.
    obligatorii: tuple[int, ...] = ()


@dataclass(frozen=True)
class Tutor:
    id: int
    nume: str
    nu_pot: frozenset[Slot] = frozenset()
    nu_prefer: frozenset[Slot] = frozenset()
    #: Orele obligatorii din orarul grupei tutorului.
    ocupat: frozenset[Slot] = frozenset()
    #: Cheia seriei tutorului („INFO|3” pentru Seria 23).
    serie: str | None = None


@dataclass(frozen=True)
class Sedinta:
    id_pozitie: int
    id_tutor: int
    zi: str
    slot: int


@dataclass
class Instanta:
    zile: tuple[str, ...]
    sloturi: tuple[int, ...]
    pozitii: list[Pozitie]
    tutori: dict[int, Tutor]
    fixate: list[Sedinta] = field(default_factory=list)
    ponderi: Ponderi = field(default_factory=Ponderi)


@dataclass
class Acoperire:
    id_pozitie: int
    materie: str
    nr_tutoriate: int
    prag: int | None
    procent: float
    grupe_neacoperite: list[str]

    @property
    def sub_prag(self) -> bool:
        return self.prag is not None and self.procent + 1e-9 < self.prag


@dataclass
class Rezultat:
    fezabil: bool
    sedinte: list[Sedinta]
    penalizare: int
    acoperire: list[Acoperire]
    mesaj: str | None = None


def cost_sedinta(inst: Instanta, p: Pozitie, t: Tutor, zi: str, slot: int) -> int:
    """Penalizarea unei ședințe, fără termenul de zi aglomerată."""
    w = inst.ponderi
    cost = w.nu_prefer if (zi, slot) in t.nu_prefer else 0
    if slot >= w.de_la_ora_tarzie:
        cost += w.ora_tarzie
    cost += w.conflict_student * sum(g.studenti for g in p.grupe if (zi, slot) in g.ocupat)
    return cost


def acoperire_pozitie(p: Pozitie, sedinte: list[Sedinta]) -> Acoperire:
    """Ce parte din studenții grupelor țintă pot ajunge la măcar o ședință (una care nu se
    suprapune cu orele grupei lor), ponderat cu numărul de studenți."""
    sloturi = {(s.zi, s.slot) for s in sedinte if s.id_pozitie == p.id}
    total = sum(g.studenti for g in p.grupe)
    neacoperite = [g for g in p.grupe if not (sloturi - g.ocupat)]
    acoperiti = total - sum(g.studenti for g in neacoperite)
    procent = 100.0 * acoperiti / total if total else 100.0
    return Acoperire(p.id, p.materie, p.nr_tutoriate, p.prag, round(procent, 1), [g.nume for g in neacoperite])


def evalueaza(inst: Instanta, sedinte: list[Sedinta]) -> int:
    """Penalizarea totală a unui set de ședințe (și pentru ajustările manuale)."""
    pozitii = {p.id: p for p in inst.pozitii}
    total = sum(
        cost_sedinta(inst, pozitii[s.id_pozitie], inst.tutori[s.id_tutor], s.zi, s.slot)
        for s in sedinte if s.id_pozitie in pozitii and s.id_tutor in inst.tutori
    )
    pe_zi: dict[tuple[int, str], int] = defaultdict(int)
    pe_tutor: dict[int, int] = defaultdict(int)
    for s in sedinte:
        pe_zi[(s.id_tutor, s.zi)] += 1
        pe_tutor[s.id_tutor] += 1
    w = inst.ponderi
    total += w.zi_aglomerata * sum(max(0, n - 1) for n in pe_zi.values())
    total += w.sedinta_in_plus * sum(max(0, n - 1) for n in pe_tutor.values())
    return total + w.serie_diferita * sum(len(potriviri_serie(inst, p, sedinte)[1]) for p in inst.pozitii)


def potriviri_serie(inst: Instanta, p: Pozitie, sedinte: list[Sedinta]) -> tuple[list[str], list[str]]:
    """Grupele țintă care au / n-au un tutoriat (fără conflict) ținut de un tutore din seria lor.
    Grupele fără serie cunoscută nu intră."""
    cu, fara = [], []
    for g in p.grupe:
        if g.serie is None:
            continue
        ok = any(s.id_pozitie == p.id and (s.zi, s.slot) not in g.ocupat
                 and (t := inst.tutori.get(s.id_tutor)) is not None and t.serie == g.serie for s in sedinte)
        (cu if ok else fara).append(g.nume)
    return cu, fara


def sloturi_posibile(inst: Instanta, t: Tutor) -> list[Slot]:
    return [(z, s) for z in inst.zile for s in inst.sloturi if (z, s) not in t.nu_pot and (z, s) not in t.ocupat]


@dataclass
class _Model:
    model: cp_model.CpModel
    x: dict[tuple[int, int, str, int], cp_model.IntVar]
    cost: cp_model.LinearExpr
    acoperit: dict[tuple[int, int], cp_model.IntVar] = field(default_factory=dict)
    nr_plasate: dict[int, cp_model.LinearExpr] = field(default_factory=dict)


def _construieste(inst: Instanta, *, elastic: bool = False, acoperire_hard: bool = True) -> _Model:
    """Modelul CP-SAT. `elastic` = numărul de ședințe pe poziție devine „cel mult” (pentru
    raportul unei instanțe fără soluție); `acoperire_hard` = pragurile de acoperire sunt
    constrângeri (altfel doar variabilele `acoperit`, pentru maximizare)."""
    m = cp_model.CpModel()
    x: dict[tuple[int, int, str, int], cp_model.IntVar] = {}
    fixate = {(f.id_pozitie, f.id_tutor, f.zi, f.slot) for f in inst.fixate}
    for p in inst.pozitii:
        for tid in p.tutori:
            t = inst.tutori.get(tid)
            if t is None:
                continue
            posibile = set(sloturi_posibile(inst, t)) | {(z, s) for (pp, tt, z, s) in fixate if (pp, tt) == (p.id, tid)}
            for z, s in sorted(posibile):
                x[(p.id, tid, z, s)] = m.NewBoolVar(f"x_{p.id}_{tid}_{z}_{s}")

    nr_plasate = {}
    for p in inst.pozitii:
        ale_ei = [v for (pid, _, _, _), v in x.items() if pid == p.id]
        nr_plasate[p.id] = sum(ale_ei)
        if elastic:
            m.Add(sum(ale_ei) <= p.nr_tutoriate)
        else:
            m.Add(sum(ale_ei) == p.nr_tutoriate)
        pe_slot: dict[Slot, list] = defaultdict(list)
        for (pid, _, z, s), v in x.items():
            if pid == p.id:
                pe_slot[(z, s)].append(v)
        for vs in pe_slot.values():
            if len(vs) > 1:
                m.Add(sum(vs) <= 1)

    pe_tutor_slot: dict[tuple[int, str, int], list] = defaultdict(list)
    pe_tutor_zi: dict[tuple[int, str], list] = defaultdict(list)
    pe_tutor: dict[int, list] = defaultdict(list)
    for (_, tid, z, s), v in x.items():
        pe_tutor_slot[(tid, z, s)].append(v)
        pe_tutor_zi[(tid, z)].append(v)
        pe_tutor[tid].append(v)
    for vs in pe_tutor_slot.values():
        if len(vs) > 1:
            m.Add(sum(vs) <= 1)

    for cheie in fixate:
        if cheie in x:
            m.Add(x[cheie] == 1)

    if not elastic:
        for p in inst.pozitii:
            for tid in p.obligatorii:
                ale_lui = [v for (pid, t, _, _), v in x.items() if pid == p.id and t == tid]
                if ale_lui:
                    m.Add(sum(ale_lui) >= 1)

    pozitii = {p.id: p for p in inst.pozitii}
    termeni = [cost_sedinta(inst, pozitii[pid], inst.tutori[tid], z, s) * v for (pid, tid, z, s), v in x.items()]
    for (tid, z), vs in pe_tutor_zi.items():
        if len(vs) > 1:
            surplus = m.NewIntVar(0, len(vs), f"zi_{tid}_{z}")
            m.Add(surplus >= sum(vs) - 1)
            termeni.append(inst.ponderi.zi_aglomerata * surplus)
    for tid, vs in pe_tutor.items():
        if len(vs) > 1:
            in_plus = m.NewIntVar(0, len(vs), f"plus_{tid}")
            m.Add(in_plus >= sum(vs) - 1)
            termeni.append(inst.ponderi.sedinta_in_plus * in_plus)
    termeni += _serie(m, inst, x)
    acoperit = _acoperire(m, inst, x, hard=acoperire_hard and not elastic)
    return _Model(m, x, sum(termeni), acoperit=acoperit, nr_plasate=nr_plasate)


def _serie(m: cp_model.CpModel, inst: Instanta, x: dict[tuple[int, int, str, int], cp_model.IntVar]) -> list:
    """Penalizarea grupelor fără un tutoriat ținut de un tutore din seria lor: potrivit[g, p] ≤
    ședințele poziției, fără conflict cu grupa, ale tutorilor din aceeași serie."""
    termeni = []
    for p in inst.pozitii:
        for g in p.grupe:
            if g.serie is None:
                continue
            ale_seriei = [v for (pid, tid, z, s), v in x.items()
                          if pid == p.id and (z, s) not in g.ocupat and inst.tutori[tid].serie == g.serie]
            potrivit = m.NewBoolVar(f"serie_{g.id}_{p.id}")
            m.Add(potrivit <= sum(ale_seriei)) if ale_seriei else m.Add(potrivit == 0)
            termeni.append(inst.ponderi.serie_diferita * (1 - potrivit))
    return termeni


def _acoperire(
    m: cp_model.CpModel, inst: Instanta, x: dict[tuple[int, int, str, int], cp_model.IntVar], *, hard: bool,
) -> dict[tuple[int, int], cp_model.IntVar]:
    """acoperit[grupă, poziție] ≤ suma ședințelor poziției fără conflict cu grupa; cu `hard`,
    fiecare grupă e acoperită și suma ponderată a grupelor acoperite ≥ pragul × totalul."""
    acoperit: dict[tuple[int, int], cp_model.IntVar] = {}
    for p in inst.pozitii:
        if not p.grupe:
            continue
        total = sum(g.studenti for g in p.grupe)
        for g in p.grupe:
            libere = [v for (pid, _, z, s), v in x.items() if pid == p.id and (z, s) not in g.ocupat]
            a = m.NewBoolVar(f"acoperit_{g.id}_{p.id}")
            m.Add(a <= sum(libere)) if libere else m.Add(a == 0)
            acoperit[(g.id, p.id)] = a
        if hard:
            # fiecare grupă poate ajunge la cel puțin un tutoriat al materiei
            for g in p.grupe:
                m.Add(acoperit[(g.id, p.id)] == 1)
            if p.prag is not None:
                m.Add(100 * sum(g.studenti * acoperit[(g.id, p.id)] for g in p.grupe) >= p.prag * total)
    return acoperit


def _sedinte(solver: cp_model.CpSolver, mm: _Model) -> list[Sedinta]:
    return sorted(
        (Sedinta(pid, tid, z, s) for (pid, tid, z, s), v in mm.x.items() if solver.Value(v)),
        key=lambda s: (s.id_pozitie, s.zi, s.slot),
    )


class _Anulare(cp_model.CpSolverSolutionCallback):
    def __init__(self, anulat: Callable[[], bool] | None) -> None:
        super().__init__()
        self._anulat = anulat

    def on_solution_callback(self) -> None:
        if self._anulat and self._anulat():
            self.StopSearch()


def _rezolva(mm: _Model, timp: float, anulat: Callable[[], bool] | None) -> tuple[cp_model.CpSolver, int]:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timp
    solver.parameters.num_workers = 8
    stare = solver.Solve(mm.model, _Anulare(anulat))
    return solver, stare


def _fixate_imposibile(inst: Instanta) -> list[str]:
    """Ședințele fixate care încalcă singure o constrângere hard."""
    probleme = []
    pozitii = {p.id: p for p in inst.pozitii}
    for f in inst.fixate:
        p, t = pozitii.get(f.id_pozitie), inst.tutori.get(f.id_tutor)
        if p is None or t is None or f.id_tutor not in p.tutori:
            probleme.append(f"ședința fixată {f.zi} {f.slot} nu mai are poziția sau tutorul")
        elif (f.zi, f.slot) in t.nu_pot or (f.zi, f.slot) in t.ocupat:
            probleme.append(f"{t.nume} nu poate {f.zi} la {f.slot} ({p.materie})")
    return probleme


def planifica(inst: Instanta, *, timp: float = 60.0, anulat: Callable[[], bool] | None = None) -> Rezultat:
    """Planificarea completă. O instanță fără soluție întoarce un raport, nu o excepție."""
    probleme = _fixate_imposibile(inst)
    if probleme:
        return Rezultat(False, [], 0, [acoperire_pozitie(p, []) for p in inst.pozitii], "; ".join(probleme))
    mm = _construieste(inst)
    mm.model.Minimize(mm.cost)
    solver, stare = _rezolva(mm, timp, anulat)
    if stare in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        sedinte = _sedinte(solver, mm)
        return Rezultat(True, sedinte, evalueaza(inst, sedinte), [acoperire_pozitie(p, sedinte) for p in inst.pozitii])
    if stare == cp_model.INFEASIBLE and any(p.grupe for p in inst.pozitii):
        rez = _acoperire_maxima(inst, timp, anulat)
        if rez is not None:
            return rez
    return _raport_fara_solutie(inst, timp, anulat, stare)


def _acoperire_maxima(inst: Instanta, timp: float, anulat: Callable[[], bool] | None) -> Rezultat | None:
    """A doua rulare: aceleași constrângeri, fără praguri; maximizează acoperirea (fiecare
    poziție cântărește la fel) și raportează procentul maxim posibil. None = nici fără praguri
    nu există soluție."""
    mm = _construieste(inst, acoperire_hard=False)
    totaluri = {p.id: sum(g.studenti for g in p.grupe) or 1 for p in inst.pozitii}
    pondere = {(g.id, p.id): round(10000 * g.studenti / totaluri[p.id]) for p in inst.pozitii for g in p.grupe}
    mm.model.Maximize(sum(pondere[k] * v for k, v in mm.acoperit.items()) - mm.cost)
    solver, st = _rezolva(mm, timp, anulat)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    sedinte = _sedinte(solver, mm)
    acoperire = [acoperire_pozitie(p, sedinte) for p in inst.pozitii]
    lipsa = [a for a in acoperire if a.sub_prag or a.grupe_neacoperite]
    mesaj = "nu toate grupele pot ajunge la un tutoriat: " + "; ".join(
        f"{a.materie}: cel mult {a.procent:g}%" + (f" din {a.prag}%" if a.prag is not None else "")
        + (f" (nu încap: {', '.join(a.grupe_neacoperite)})" if a.grupe_neacoperite else "")
        for a in lipsa
    )
    return Rezultat(False, sedinte, evalueaza(inst, sedinte), acoperire, mesaj)


def _raport_fara_solutie(inst: Instanta, timp: float, anulat: Callable[[], bool] | None, stare: int) -> Rezultat:
    """Modul elastic: câte ședințe încap pe fiecare poziție și unde rămân lipsuri."""
    mm = _construieste(inst, elastic=True)
    mm.model.Maximize(1000 * sum(mm.nr_plasate.values()) - mm.cost)
    solver, st = _rezolva(mm, timp, anulat)
    sedinte = _sedinte(solver, mm) if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) else []
    lipsuri = []
    for p in inst.pozitii:
        n = sum(1 for s in sedinte if s.id_pozitie == p.id)
        if n < p.nr_tutoriate:
            lipsuri.append(f"{p.materie}: {n} din {p.nr_tutoriate} ședințe (tutori sau ore libere insuficiente)")
    motiv = "timpul s-a terminat fără o soluție" if stare == cp_model.UNKNOWN else "nu există o planificare care să respecte toate constrângerile"
    mesaj = motiv + (": " + "; ".join(lipsuri) if lipsuri else "")
    return Rezultat(False, sedinte, evalueaza(inst, sedinte), [acoperire_pozitie(p, sedinte) for p in inst.pozitii], mesaj)
