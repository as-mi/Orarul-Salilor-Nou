"""Planificarea tutoriatelor cu OR-Tools CP-SAT (pe tiparul `app/generator/model.py`).

Date pure (fără bază de date): `Instanta` → `planifica()` → `Rezultat`. Încărcarea din bază e în
`date.py`, rularea asincronă în `worker.py`, variantele de rezervă în `rezerve.py`.

O `Sedinta` e un tutor într-un slot (zi, ora de început a unui interval de `durata` = 2 ore, la
orice oră întreagă: 10–12 și 11–13 se suprapun); ședințele aceleiași poziții din același slot
formează un tutoriat, ținut de 1–3 tutori. Variabile:
y[poziție, slot] (poziția are un tutoriat acolo) și x[poziție, tutor, slot] (tutorul îl ține).
Tutorii unei poziții sunt candidații (aplicanții acceptați pe materie): repartiția o face solverul.

Constrângeri hard:
- fiecare poziție are exact `nr_tutoriate` tutoriate, fiecare cu 1–3 tutori;
- fiecare grupă țintă poate ajunge la cel puțin un tutoriat al fiecărei materii (la o materie
  cu un singur tutoriat, el e convenabil pentru toate seriile);
- în fiecare oră rămâne câte o sală liberă pentru fiecare tutoriat în desfășurare: laboratoarele
  pentru cele care cer laborator, iar sălile de seminar și laboratoarele pentru toate (sălile nu
  se alocă: de asta se ocupă comisia de orare);
- tutorii alocați de mână (`obligatorii`) țin măcar o ședință a poziției;
- un tutor nu e în două locuri deodată (nici în două tutoriate care se suprapun parțial); nimic
  pe „Nu pot” și peste orele obligatorii ale lui;
- ședințele fixate de responsabil rămân unde sunt.

Penalizări (minimizate), de la cea mai grea: tutorii nefolosiți (cât mai mulți tutori repartizați,
întâi cei care mai au nevoie de ore de practică), „Nu prefer”, ședințele în plus ale aceluiași
tutor (nu un tutore la șapte materii), prietenii care au cerut să țină împreună și nu țin,
suprapunerea cu orele grupelor țintă (ponderată după studenți), mai multe ședințe în aceeași zi,
orele târzii și grupele fără un tutore din seria lor (Seria 23 → Seria 13). Prieteniile și seria
cedează mereu în fața acoperirii, care e hard.

Fără soluție, o a doua rulare maximizează acoperirea și raportează, pe fiecare materie, procentul
maxim posibil și grupele care nu încap; a treia (elastică) spune câte tutoriate încap.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from ortools.sat.python import cp_model

Slot = tuple[str, int]


def ore_ocupate(slot: int, durata: int) -> range:
    """Orele (de început) în care se desfășoară un tutoriat care începe la `slot`."""
    return range(slot, slot + durata)


def inceputuri_atinse(ore: frozenset[Slot] | set[Slot], sloturi: tuple[int, ...], durata: int) -> frozenset[Slot]:
    """Sloturile (începuturile de tutoriat) care ating măcar una dintre orele date: din
    disponibilitatea pe ore („Nu pot” 11–12) cea pe tutoriate (10–12 și 11–13 nu se pot)."""
    return frozenset((z, s) for (z, h) in ore for s in sloturi if h in ore_ocupate(s, durata))


@dataclass(frozen=True)
class Ponderi:
    nu_prefer: int = 20
    ora_tarzie: int = 5
    zi_aglomerata: int = 8
    #: Pe student al unei grupe țintă care are oră în slotul tutoriatului.
    conflict_student: int = 1
    #: Orele de la care un tutoriat e „târziu”.
    de_la_ora_tarzie: int = 18
    #: Pe grupă țintă fără un tutoriat ținut de un tutore din seria ei.
    serie_diferita: int = 6
    #: Pe fiecare ședință a unui tutor peste prima (în toată campania).
    sedinta_in_plus: int = 15
    #: Pe tutor candidat care nu ține niciun tutoriat…
    tutor_nefolosit: int = 40
    #: … plus 1 la fiecare `ore_pe_punct` ore de practică de care mai are nevoie (cel mult 10).
    ore_pe_punct: int = 10
    #: Pe pereche de prieteni (cerută în formular) care nu țin niciun tutoriat împreună.
    prieteni_separati: int = 12
    #: Pe loc în clasamentul candidaților materiei (criteriile de selecție): primul nu costă nimic.
    rang: int = 3
    #: Pe grupă țintă cu predare în engleză (INFO-EN) fără un tutoriat ținut de un tutore care
    #: predă și în engleză (cu certificat B2).
    fara_engleza: int = 10


@dataclass(frozen=True)
class Sali:
    """Sălile libere toată săptămâna într-o oră: de seminar (fără laboratoare) și laboratoare."""
    seminar: int
    laborator: int


@dataclass(frozen=True)
class GrupaTinta:
    id: int
    nume: str
    #: NR_STUDENTI, cu 1 când lipsește.
    studenti: int
    ocupat: frozenset[Slot] = frozenset()
    #: Cheia seriei („INFO|3” pentru Seria 13), comparată cu a tutorului.
    serie: str | None = None
    #: Grupa învață în engleză (INFO-EN, la comun cu tutoriatele INFO).
    engleza: bool = False


@dataclass(frozen=True)
class Pozitie:
    id: int
    materie: str
    nr_tutoriate: int
    tutori: tuple[int, ...]
    grupe: tuple[GrupaTinta, ...] = ()
    #: Tutorii alocați de mână: țin măcar o ședință.
    obligatorii: tuple[int, ...] = ()
    #: Tutorii care au nevoie de laborator pentru această materie (restul: sală de seminar).
    laborator: frozenset[int] = frozenset()
    #: Candidații în ordinea criteriilor de selecție (cel mai potrivit primul); gol = fără preferință.
    ordine: tuple[int, ...] = ()

    def rang(self, id_tutor: int) -> int:
        """Locul tutorului în clasamentul materiei (0 = primul; cei neclasați după toți)."""
        return self.ordine.index(id_tutor) if id_tutor in self.ordine else len(self.ordine)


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
    #: De câte ore de practică mai are nevoie.
    ore_practica: int = 0
    #: Tutorii cu care a cerut să țină tutoriatul.
    prieteni: frozenset[int] = frozenset()
    #: Ține tutoriatul și în engleză (a bifat în formular, cu certificat B2).
    engleza: bool = False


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
    #: Sălile libere pe oră (zi, ora de început); None = necunoscute (fără constrângerea de săli).
    sali: dict[Slot, Sali] | None = None
    max_tutori: int = 3
    #: Câte ore ține un tutoriat.
    durata: int = 2

    def ore(self, slot: int) -> range:
        return ore_ocupate(slot, self.durata)


@dataclass
class Acoperire:
    id_pozitie: int
    materie: str
    nr_tutoriate: int
    procent: float
    grupe_neacoperite: list[str]
    #: De ce nu se poate acoperi tot (de exemplu „fără candidați”); None = vezi grupele.
    motiv: str | None = None

    @property
    def de_gestionat(self) -> bool:
        """Ținta e ca 100% din studenți să poată ajunge la un tutoriat; altfel, materia rămâne
        de gestionat manual (responsabilii / CD-DD)."""
        return bool(self.grupe_neacoperite) or self.motiv is not None


@dataclass
class Rezultat:
    fezabil: bool
    sedinte: list[Sedinta]
    penalizare: int
    acoperire: list[Acoperire]
    mesaj: str | None = None


def tutoriate(sedinte: list[Sedinta]) -> dict[tuple[int, str, int], list[int]]:
    """Tutoriatele unui set de ședințe: (poziție, zi, slot) → tutorii lui."""
    rez: dict[tuple[int, str, int], list[int]] = defaultdict(list)
    for s in sedinte:
        if s.id_tutor not in rez[(s.id_pozitie, s.zi, s.slot)]:
            rez[(s.id_pozitie, s.zi, s.slot)].append(s.id_tutor)
    return dict(rez)


def tip_sala(p: Pozitie | None, tutori: list[int]) -> str:
    """Laborator dacă măcar un tutor are nevoie de el pentru materie; altfel sală de seminar."""
    return "laborator" if p is not None and any(t in p.laborator for t in tutori) else "seminar"


def cost_tutoriat(inst: Instanta, p: Pozitie, zi: str, slot: int) -> int:
    """Penalizarea locului unui tutoriat: ora târzie și studenții țintă care au oră atunci."""
    w = inst.ponderi
    cost = w.ora_tarzie if slot >= w.de_la_ora_tarzie else 0
    return cost + w.conflict_student * sum(g.studenti for g in p.grupe if (zi, slot) in g.ocupat)


def pondere_nefolosit(inst: Instanta, t: Tutor) -> int:
    w = inst.ponderi
    return w.tutor_nefolosit + min(10, max(0, t.ore_practica) // max(1, w.ore_pe_punct))


def perechi_prieteni(inst: Instanta) -> list[tuple[int, int]]:
    """Perechile (cerute de măcar unul dintre ei) de tutori din instanță, fiecare o dată."""
    rez = set()
    for t in inst.tutori.values():
        for f in t.prieteni:
            if f in inst.tutori and f != t.id:
                rez.add((min(t.id, f), max(t.id, f)))
    return sorted(rez)


def acoperire_pozitie(p: Pozitie, sedinte: list[Sedinta]) -> Acoperire:
    """Ce parte din studenții grupelor țintă pot ajunge la măcar un tutoriat (unul care nu se
    suprapune cu orele grupei lor), ponderat cu numărul de studenți."""
    sloturi = {(s.zi, s.slot) for s in sedinte if s.id_pozitie == p.id}
    total = sum(g.studenti for g in p.grupe)
    neacoperite = [g for g in p.grupe if not (sloturi - g.ocupat)]
    acoperiti = total - sum(g.studenti for g in neacoperite)
    procent = 100.0 * acoperiti / total if total else 100.0
    return Acoperire(p.id, p.materie, p.nr_tutoriate, round(procent, 1), [g.nume for g in neacoperite])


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


def potriviri_engleza(inst: Instanta, p: Pozitie, sedinte: list[Sedinta]) -> tuple[list[str], list[str]]:
    """Grupele țintă în engleză (INFO-EN) care au / n-au un tutoriat (fără conflict) ținut de un
    tutore care predă și în engleză."""
    cu, fara = [], []
    for g in p.grupe:
        if not g.engleza:
            continue
        ok = any(s.id_pozitie == p.id and (s.zi, s.slot) not in g.ocupat
                 and (t := inst.tutori.get(s.id_tutor)) is not None and t.engleza for s in sedinte)
        (cu if ok else fara).append(g.nume)
    return cu, fara


def evalueaza(inst: Instanta, sedinte: list[Sedinta]) -> int:
    """Penalizarea totală a unui set de ședințe (aceeași funcție obiectiv ca a solverului)."""
    pozitii, w = {p.id: p for p in inst.pozitii}, inst.ponderi
    total = sum(cost_tutoriat(inst, pozitii[pid], z, s) for (pid, z, s) in tutoriate(sedinte) if pid in pozitii)
    total += sum(w.nu_prefer for x in sedinte if (t := inst.tutori.get(x.id_tutor)) and (x.zi, x.slot) in t.nu_prefer)
    total += sum(w.rang * pozitii[x.id_pozitie].rang(x.id_tutor) for x in sedinte if x.id_pozitie in pozitii)
    pe_zi: dict[tuple[int, str], int] = defaultdict(int)
    pe_tutor: dict[int, int] = defaultdict(int)
    for x in sedinte:
        pe_zi[(x.id_tutor, x.zi)] += 1
        pe_tutor[x.id_tutor] += 1
    total += w.zi_aglomerata * sum(max(0, n - 1) for n in pe_zi.values())
    total += w.sedinta_in_plus * sum(max(0, n - 1) for n in pe_tutor.values())
    total += sum(pondere_nefolosit(inst, t) for t in inst.tutori.values() if t.id not in pe_tutor and _candidat(inst, t.id))
    impreuna = {frozenset(ts) for ts in tutoriate(sedinte).values()}
    total += w.prieteni_separati * sum(
        1 for a, b in perechi_prieteni(inst) if not any(a in g and b in g for g in impreuna))
    total += w.fara_engleza * sum(len(potriviri_engleza(inst, p, sedinte)[1]) for p in inst.pozitii)
    return total + w.serie_diferita * sum(len(potriviri_serie(inst, p, sedinte)[1]) for p in inst.pozitii)


def _candidat(inst: Instanta, tid: int) -> bool:
    return any(tid in p.tutori for p in inst.pozitii)


def sloturi_posibile(inst: Instanta, t: Tutor) -> list[Slot]:
    return [(z, s) for z in inst.zile for s in inst.sloturi if (z, s) not in t.nu_pot and (z, s) not in t.ocupat]


@dataclass
class _Model:
    model: cp_model.CpModel
    x: dict[tuple[int, int, str, int], cp_model.IntVar]
    y: dict[tuple[int, str, int], cp_model.IntVar]
    cost: cp_model.LinearExpr
    acoperit: dict[tuple[int, int], cp_model.IntVar] = field(default_factory=dict)
    nr_plasate: dict[int, cp_model.LinearExpr] = field(default_factory=dict)


def _variabile(m: cp_model.CpModel, inst: Instanta) -> tuple[dict, dict]:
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
    y = {(pid, z, s): m.NewBoolVar(f"y_{pid}_{z}_{s}") for (pid, _, z, s) in x}
    for cheie in fixate:
        if cheie in x:
            m.Add(x[cheie] == 1)
    return x, y


def _construieste(inst: Instanta, *, elastic: bool = False, acoperire_hard: bool = True) -> _Model:
    """Modelul CP-SAT. `elastic` = numărul de tutoriate pe poziție devine „cel mult” (pentru
    raportul unei instanțe fără soluție); `acoperire_hard` = fiecare grupă acoperită e o
    constrângere (altfel doar variabilele `acoperit`, pentru maximizare)."""
    m = cp_model.CpModel()
    x, y = _variabile(m, inst)
    pe_tutoriat: dict[tuple[int, str, int], list[tuple[int, cp_model.IntVar]]] = defaultdict(list)
    for (pid, tid, z, s), v in x.items():
        pe_tutoriat[(pid, z, s)].append((tid, v))
        m.Add(v <= y[(pid, z, s)])
    for k, tvs in pe_tutoriat.items():
        m.Add(sum(v for _, v in tvs) >= y[k])
        m.Add(sum(v for _, v in tvs) <= inst.max_tutori * y[k])

    nr_plasate = {}
    for p in inst.pozitii:
        ale_ei = [v for (pid, _, _), v in y.items() if pid == p.id]
        nr_plasate[p.id] = sum(ale_ei)
        m.Add(sum(ale_ei) <= p.nr_tutoriate) if elastic else m.Add(sum(ale_ei) == p.nr_tutoriate)
        if not elastic:
            for tid in p.obligatorii:
                ale_lui = [v for (pid, t, _, _), v in x.items() if pid == p.id and t == tid]
                if ale_lui:
                    m.Add(sum(ale_lui) >= 1)

    termeni = _termeni_tutori(m, inst, x)
    pozitii = {p.id: p for p in inst.pozitii}
    termeni += [cost_tutoriat(inst, pozitii[pid], z, s) * v for (pid, z, s), v in y.items()]
    _sali(m, inst, pe_tutoriat, y)
    termeni += _prieteni(m, inst, x)
    termeni += _serie(m, inst, x)
    termeni += _engleza(m, inst, x)
    acoperit = _acoperire(m, inst, y, hard=acoperire_hard and not elastic)
    return _Model(m, x, y, sum(termeni), acoperit=acoperit, nr_plasate=nr_plasate)


def _termeni_tutori(m: cp_model.CpModel, inst: Instanta, x: dict) -> list:
    """Un tutor într-un singur loc; „Nu prefer”, locul în clasamentul materiei, ziua aglomerată,
    ședințele în plus și tutorii nefolosiți."""
    w = inst.ponderi
    pozitii = {p.id: p for p in inst.pozitii}
    pe_tutor_ora: dict[tuple[int, str, int], list] = defaultdict(list)
    pe_tutor_zi: dict[tuple[int, str], list] = defaultdict(list)
    pe_tutor: dict[int, list] = defaultdict(list)
    termeni = []
    for (pid, tid, z, s), v in x.items():
        if rang := pozitii[pid].rang(tid):
            termeni.append(w.rang * rang * v)
        for h in inst.ore(s):
            pe_tutor_ora[(tid, z, h)].append(v)
        pe_tutor_zi[(tid, z)].append(v)
        pe_tutor[tid].append(v)
        if (z, s) in inst.tutori[tid].nu_prefer:
            termeni.append(w.nu_prefer * v)
    for vs in pe_tutor_ora.values():
        if len(vs) > 1:
            m.Add(sum(vs) <= 1)
    for (tid, z), vs in pe_tutor_zi.items():
        if len(vs) > 1:
            surplus = m.NewIntVar(0, len(vs), f"zi_{tid}_{z}")
            m.Add(surplus >= sum(vs) - 1)
            termeni.append(w.zi_aglomerata * surplus)
    for tid, vs in pe_tutor.items():
        folosit = m.NewBoolVar(f"folosit_{tid}")
        m.Add(folosit <= sum(vs))
        termeni.append(pondere_nefolosit(inst, inst.tutori[tid]) * (1 - folosit))
        if len(vs) > 1:
            in_plus = m.NewIntVar(0, len(vs), f"plus_{tid}")
            m.Add(in_plus >= sum(vs) - 1)
            termeni.append(w.sedinta_in_plus * in_plus)
    # candidații fără niciun slot posibil rămân nefolosiți: penalizare constantă, ca în `evalueaza`
    termeni += [pondere_nefolosit(inst, t) for t in inst.tutori.values() if t.id not in pe_tutor and _candidat(inst, t.id)]
    return termeni


def _sali(m: cp_model.CpModel, inst: Instanta, pe_tutoriat: dict, y: dict) -> None:
    """În fiecare oră: tutoriatele în desfășurare cu laborator ≤ laboratoarele libere, toate ≤
    sălile libere."""
    if inst.sali is None:
        return
    pozitii = {p.id: p for p in inst.pozitii}
    pe_ora: dict[Slot, list] = defaultdict(list)
    lab_pe_ora: dict[Slot, list] = defaultdict(list)
    for (pid, z, s), v in y.items():
        cer_lab = [xv for tid, xv in pe_tutoriat[(pid, z, s)] if tid in pozitii[pid].laborator]
        lab = None
        if cer_lab:
            lab = m.NewBoolVar(f"lab_{pid}_{z}_{s}")
            for xv in cer_lab:
                m.Add(lab >= xv)
        for h in inst.ore(s):
            pe_ora[(z, h)].append(v)
            if lab is not None:
                lab_pe_ora[(z, h)].append(lab)
    for ora, vs in pe_ora.items():
        libere = inst.sali.get(ora, Sali(0, 0))
        m.Add(sum(vs) <= libere.seminar + libere.laborator)
        if lab_pe_ora.get(ora):
            m.Add(sum(lab_pe_ora[ora]) <= libere.laborator)


def _prieteni(m: cp_model.CpModel, inst: Instanta, x: dict) -> list:
    """Penalizarea perechilor de prieteni care nu țin niciun tutoriat împreună."""
    termeni = []
    for a, b in perechi_prieteni(inst):
        comune = []
        for (pid, tid, z, s), va in x.items():
            if tid == a and (vb := x.get((pid, b, z, s))) is not None:
                ambii = m.NewBoolVar(f"ambii_{a}_{b}_{pid}_{z}_{s}")
                m.Add(ambii <= va)
                m.Add(ambii <= vb)
                comune.append(ambii)
        impreuna = m.NewBoolVar(f"prieteni_{a}_{b}")
        m.Add(impreuna <= sum(comune)) if comune else m.Add(impreuna == 0)
        termeni.append(inst.ponderi.prieteni_separati * (1 - impreuna))
    return termeni


def _serie(m: cp_model.CpModel, inst: Instanta, x: dict) -> list:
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


def _engleza(m: cp_model.CpModel, inst: Instanta, x: dict) -> list:
    """Penalizarea grupelor în engleză fără un tutoriat ținut de un tutore care predă și în
    engleză: cu_engleza[g, p] ≤ ședințele poziției, fără conflict cu grupa, ale acestor tutori."""
    termeni = []
    for p in inst.pozitii:
        for g in p.grupe:
            if not g.engleza:
                continue
            ale_lor = [v for (pid, tid, z, s), v in x.items()
                       if pid == p.id and (z, s) not in g.ocupat and inst.tutori[tid].engleza]
            cu_engleza = m.NewBoolVar(f"engleza_{g.id}_{p.id}")
            m.Add(cu_engleza <= sum(ale_lor)) if ale_lor else m.Add(cu_engleza == 0)
            termeni.append(inst.ponderi.fara_engleza * (1 - cu_engleza))
    return termeni


def _acoperire(m: cp_model.CpModel, inst: Instanta, y: dict, *, hard: bool) -> dict[tuple[int, int], cp_model.IntVar]:
    """acoperit[grupă, poziție] ≤ tutoriatele poziției fără conflict cu grupa; cu `hard`, fiecare
    grupă e acoperită."""
    acoperit: dict[tuple[int, int], cp_model.IntVar] = {}
    for p in inst.pozitii:
        if not p.grupe:
            continue
        for g in p.grupe:
            libere = [v for (pid, z, s), v in y.items() if pid == p.id and (z, s) not in g.ocupat]
            a = m.NewBoolVar(f"acoperit_{g.id}_{p.id}")
            m.Add(a <= sum(libere)) if libere else m.Add(a == 0)
            acoperit[(g.id, p.id)] = a
        if hard:
            for g in p.grupe:
                m.Add(acoperit[(g.id, p.id)] == 1)
    return acoperit


def _sedinte(solver: cp_model.CpSolver, mm: _Model) -> list[Sedinta]:
    return sorted(
        (Sedinta(pid, tid, z, s) for (pid, tid, z, s), v in mm.x.items() if solver.Value(v)),
        key=lambda s: (s.id_pozitie, s.zi, s.slot, s.id_tutor),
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
    """Planificarea completă. O instanță fără soluție întoarce un raport, nu o excepție. Pozițiile
    fără niciun candidat rămân neplanificate (responsabilul a confirmat) și sunt numite în mesaj."""
    fara = [p for p in inst.pozitii if not p.tutori]
    if not fara:
        return _planifica(inst, timp, anulat)
    rez = _planifica(replace(inst, pozitii=[p for p in inst.pozitii if p.tutori]), timp, anulat)
    nota = "fără candidați, de gestionat manual: " + ", ".join(p.materie for p in fara)
    fara_tutori = [replace(acoperire_pozitie(p, []), motiv="fără candidați") for p in fara]
    return Rezultat(rez.fezabil, rez.sedinte, rez.penalizare, [*rez.acoperire, *fara_tutori],
                    f"{rez.mesaj}; {nota}" if rez.mesaj else nota)


def _planifica(inst: Instanta, timp: float, anulat: Callable[[], bool] | None) -> Rezultat:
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
    """A doua rulare: aceleași constrângeri, fără acoperirea obligatorie; maximizează acoperirea
    (fiecare poziție cântărește la fel, peste orice altă preferință) și raportează procentul maxim
    posibil. None = nici așa nu există soluție."""
    mm = _construieste(inst, acoperire_hard=False)
    totaluri = {p.id: sum(g.studenti for g in p.grupe) or 1 for p in inst.pozitii}
    pondere = {(g.id, p.id): round(100000 * g.studenti / totaluri[p.id]) for p in inst.pozitii for g in p.grupe}
    mm.model.Maximize(sum(pondere[k] * v for k, v in mm.acoperit.items()) - mm.cost)
    solver, st = _rezolva(mm, timp, anulat)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    sedinte = _sedinte(solver, mm)
    acoperire = [acoperire_pozitie(p, sedinte) for p in inst.pozitii]
    lipsa = [a for a in acoperire if a.de_gestionat]
    mesaj = "nu toți studenții pot ajunge la un tutoriat, de gestionat manual: " + "; ".join(
        f"{a.materie} ({', '.join(a.grupe_neacoperite)})" for a in lipsa
    )
    return Rezultat(False, sedinte, evalueaza(inst, sedinte), acoperire, mesaj)


def _raport_fara_solutie(inst: Instanta, timp: float, anulat: Callable[[], bool] | None, stare: int) -> Rezultat:
    """Modul elastic: câte tutoriate încap pe fiecare poziție și unde rămân lipsuri."""
    mm = _construieste(inst, elastic=True)
    mm.model.Maximize(100000 * sum(mm.nr_plasate.values()) - mm.cost)
    solver, st = _rezolva(mm, timp, anulat)
    sedinte = _sedinte(solver, mm) if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) else []
    lipsuri = []
    for p in inst.pozitii:
        n = len({(s.zi, s.slot) for s in sedinte if s.id_pozitie == p.id})
        if n < p.nr_tutoriate:
            lipsuri.append(f"{p.materie}: {n} din {p.nr_tutoriate} tutoriate (tutori, ore sau săli libere insuficiente)")
    motiv = "timpul s-a terminat fără o soluție" if stare == cp_model.UNKNOWN else "nu există o planificare care să respecte toate constrângerile"
    mesaj = motiv + (": " + "; ".join(lipsuri) if lipsuri else "")
    return Rezultat(False, sedinte, evalueaza(inst, sedinte), [acoperire_pozitie(p, sedinte) for p in inst.pozitii], mesaj)
