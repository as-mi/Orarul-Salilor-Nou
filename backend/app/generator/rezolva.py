"""Orchestrarea: preverificări → A (timp) → B (săli) → C (LNS), cu progres și anulare.

- A optimizează aproape toți termenii, cu sălile ca numărători pe categorii.
- B atribuie sălile cu timpii din A; dacă nu reușește, se rezolvă integrat (timp + săli) pornind
  din soluția A.
- C (Large Neighbourhood Search): eliberează repetat o vecinătate (o grupă, un profesor, o zi,
  activitățile cele mai costisitoare), fixează restul și re-rezolvă integrat; păstrează doar
  îmbunătățirile confirmate de verificatorul independent.

Aceeași funcție face și re-optimizarea parțială: `vecinatate` = activitățile care se pot mișca,
`referinta` = varianta de pornire (termenul de stabilitate)."""
from __future__ import annotations

import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from .conflicte import diagnosticheaza
from .constructiv import construieste
from .instanta import Instanta, Plasare
from .model import ModelOrar
from .preverificari import Constatare, preverifica
from .verificare import Evaluare, evalueaza

STARI_CP = {
    cp_model.OPTIMAL: "optim",
    cp_model.FEASIBLE: "fezabil",
    cp_model.INFEASIBLE: "imposibil",
    cp_model.UNKNOWN: "necunoscut",
    cp_model.MODEL_INVALID: "model invalid",
}


@dataclass
class BlocareP:
    timp: bool
    sala: bool


@dataclass
class Rezultat:
    stare: str  # ok | partial | imposibil | fara_solutie | anulat
    mesaj: str
    plasari: dict[int, Plasare] | None = None
    evaluare: Evaluare | None = None
    preverificari: list[Constatare] = field(default_factory=list)
    conflicte: dict | None = None
    etape: list[dict] = field(default_factory=list)


class Sesiune:
    """Starea comună a unei rulări: termenul, progresul raportat, anularea."""

    def __init__(
        self,
        timp: float,
        fire: int,
        saminta: int,
        progres: Callable[[dict], None] | None,
        anulat: Callable[[], bool] | None,
    ) -> None:
        self.t0 = time.monotonic()
        self.termen = self.t0 + timp
        self.fire = max(1, fire)
        self.saminta = saminta
        self._progres = progres
        self._anulat = anulat or (lambda: False)
        self.istoric: list[tuple[float, int]] = []
        self.etapa = ""
        self.cost: int | None = None
        self.margine: float | None = None
        self.oprit = False

    def ramas(self) -> float:
        return max(0.0, self.termen - time.monotonic())

    def scurs(self) -> float:
        return time.monotonic() - self.t0

    def anulat(self) -> bool:
        if not self.oprit and self._anulat():
            self.oprit = True
        return self.oprit

    def raporteaza(self, **extra: object) -> None:
        if self._progres is None:
            return
        self._progres(
            {
                "etapa": self.etapa,
                "timp": round(self.scurs(), 1),
                "cost": self.cost,
                "margine": self.margine,
                "istoric": self.istoric[-200:],
                **extra,
            }
        )


class _Callback(cp_model.CpSolverSolutionCallback):
    def __init__(self, ses: Sesiune, constanta: int = 0, raporteaza_cost: bool = True) -> None:
        super().__init__()
        self.ses = ses
        self.raporteaza_cost = raporteaza_cost
        self.solutii = 0

    def on_solution_callback(self) -> None:
        self.solutii += 1
        if self.raporteaza_cost:
            self.ses.cost = int(self.ObjectiveValue())
            self.ses.margine = float(self.BestObjectiveBound())
            self.ses.istoric.append((round(self.ses.scurs(), 1), self.ses.cost))
        if self.ses.anulat():
            self.StopSearch()


def ruleaza(model: ModelOrar, ses: Sesiune, timp: float, *, raporteaza_cost: bool = True, obiectiv: bool = True):
    """Rezolvă modelul cu limită de timp; un fir separat urmărește anularea și trimite progresul."""
    if obiectiv:
        model.obiectiv()
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(1.0, timp)
    solver.parameters.num_workers = ses.fire
    solver.parameters.random_seed = ses.saminta
    cb = _Callback(ses, raporteaza_cost=raporteaza_cost)
    gata = threading.Event()

    def paznic() -> None:
        while not gata.wait(1.0):
            if ses.anulat():
                solver.StopSearch()
            ses.raporteaza()

    fir = threading.Thread(target=paznic, daemon=True)
    fir.start()
    try:
        status = solver.Solve(model.m, cb)
    finally:
        gata.set()
        fir.join(timeout=2)
    plasari = None
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        plasari = model.plasari(solver.BooleanValue)
    return status, solver, plasari


def _etapa(ses: Sesiune, nume: str, model: ModelOrar | None = None) -> None:
    ses.etapa = nume
    ses.raporteaza(**({"model": model.statistici()} if model is not None else {}))


def genereaza(
    inst: Instanta,
    *,
    timp: float = 120,
    fire: int = 8,
    saminta: int = 0,
    baza: dict[int, Plasare] | None = None,
    blocari: dict[int, BlocareP] | None = None,
    vecinatate: set[int] | None = None,
    referinta: dict[int, Plasare] | None = None,
    progres: Callable[[dict], None] | None = None,
    anulat: Callable[[], bool] | None = None,
    lns: bool = True,
    porneste_din_baza: bool = False,
) -> Rezultat:
    ses = Sesiune(timp, fire, saminta, progres, anulat)
    baza = baza or {}
    blocari = blocari or {}
    etape: list[dict] = []

    blocari_timp = {a: baza[a] for a, b in blocari.items() if b.timp and a in baza and a in inst.acts}
    blocari_sala = {
        a: baza[a].sala for a, b in blocari.items() if b.sala and a in baza and baza[a].sala is not None and a in inst.acts
    }
    _etapa(ses, "preverificari")
    pre = preverifica(inst, blocari_timp)
    if any(c.nivel == "eroare" for c in pre):
        return Rezultat("imposibil", "preverificările au găsit cerințe imposibile", preverificari=pre)

    fixe: dict[int, Plasare] = {a: Plasare(*p.timp()) for a, p in blocari_timp.items()}
    sali_fixe = dict(blocari_sala)
    if vecinatate is not None:
        for a, p in baza.items():
            if a in inst.acts and a not in vecinatate:
                fixe[a] = Plasare(*p.timp())
                if p.sala is not None:
                    sali_fixe.setdefault(a, p.sala)
    mobile = [a for a in inst.acts if a not in fixe]

    # --- A: timpul. Pornire constructivă (sau varianta de bază), reparare locală, iar dacă
    # repararea nu ajunge, modelul complet (care poate și dovedi imposibilitatea). ---
    _etapa(ses, "constructiv")
    if porneste_din_baza and baza:
        sol: dict[int, Plasare] | None = {a: Plasare(*p.timp()) for a, p in baza.items() if a in inst.acts}
        sol.update(fixe)
    else:
        # trei porniri constructive cu semințe diferite; rămâne cea cu cele mai puține încălcări,
        # apoi cu costul cel mai mic (la egalitate, prima)
        candidati = []
        for k in range(3):
            cand, _nep = construieste(inst, fixe=fixe, saminta=saminta + k)
            ev_c = evalueaza(inst, cand, cu_sali=False, referinta=referinta)
            candidati.append(((len(ev_c.incalcari), ev_c.cost, k), cand))
        sol = min(candidati, key=lambda c: c[0])[1]
    assert sol is not None
    ev_a = evalueaza(inst, sol, cu_sali=False, referinta=referinta)
    etape.append({"etapa": "constructiv", "cost": ev_a.cost, "incalcari": len(ev_a.incalcari), "timp": round(ses.scurs(), 1)})
    # curba de cost urmărește doar orare valide; până atunci progresul arată etapa
    if ev_a.valida:
        ses.cost = ev_a.cost
        ses.istoric.append((round(ses.scurs(), 1), ev_a.cost))

    if not ev_a.valida and not ses.anulat():
        _etapa(ses, "reparare")
        sol, ev_a, st_rep = _repara(inst, ses, sol, ev_a, set(mobile), fixe, referinta, ses.ramas() * 0.35)
        etape.append({"etapa": "reparare", **st_rep})

    if not ev_a.valida and not ses.anulat():
        ma = ModelOrar(inst, fixe=fixe, cu_sali=False, referinta=referinta)
        _etapa(ses, "timp", ma)
        ma.hint(sol)
        status, solver, sol_m = ruleaza(ma, ses, ses.ramas() * (0.6 if lns else 0.8))
        etape.append({"etapa": "timp", "stare": STARI_CP.get(status, str(status)), "timp": round(solver.WallTime(), 1), **ma.statistici()})
        if status == cp_model.INFEASIBLE:
            _etapa(ses, "diagnostic")
            conf = diagnosticheaza(
                inst, fixe={a: p for a, p in fixe.items() if a not in blocari_timp}, blocari_timp=blocari_timp,
                timp=max(20.0, ses.ramas()), fire=ses.fire, anulat=ses.anulat,
            )
            return Rezultat("imposibil", conf["mesaj"], preverificari=pre, conflicte=conf, etape=etape)
        if sol_m is None:
            stare = "anulat" if ses.anulat() else "fara_solutie"
            mesaj = (
                "rularea a fost anulată înainte de prima soluție"
                if stare == "anulat"
                else "nicio soluție în timpul dat: mărește limita de timp sau relaxează (modul elastic) familiile strânse"
            )
            return Rezultat(stare, mesaj, plasari=sol, evaluare=ev_a, preverificari=pre, etape=etape)
        sol = sol_m

    # --- B: sălile ---
    timpi = {a: Plasare(*p.timp()) for a, p in sol.items()}
    mb = ModelOrar(inst, fixe=timpi, sali_fixe=sali_fixe, cu_sali=True, referinta=referinta)
    _etapa(ses, "sali", mb)
    mb.hint(baza)
    status_b, solver_b, sol_b = ruleaza(mb, ses, max(5.0, ses.ramas() * 0.4), raporteaza_cost=False)
    etape.append({"etapa": "sali", "stare": STARI_CP.get(status_b, str(status_b)), "timp": round(solver_b.WallTime(), 1), **mb.statistici()})
    if sol_b is None and not ses.anulat():
        mi = ModelOrar(inst, fixe=fixe, sali_fixe=sali_fixe, cu_sali=True, referinta=referinta)
        _etapa(ses, "integrat", mi)
        mi.hint(sol)
        status_i, solver_i, sol_b = ruleaza(mi, ses, max(10.0, ses.ramas() * 0.8))
        etape.append({"etapa": "integrat", "stare": STARI_CP.get(status_i, str(status_i)), "timp": round(solver_i.WallTime(), 1), **mi.statistici()})
    if sol_b is None:
        ev = evalueaza(inst, sol, cu_sali=False, referinta=referinta)
        return Rezultat(
            "partial",
            "timpii au fost generați, dar sălile nu au putut fi atribuite: verifică numărul și capacitatea sălilor",
            plasari=sol, evaluare=ev, preverificari=pre, etape=etape,
        )

    curent = sol_b
    ev = evalueaza(inst, curent, cu_sali=True, referinta=referinta)
    ses.cost = ev.cost
    ses.istoric.append((round(ses.scurs(), 1), ev.cost))

    # --- C: LNS ---
    if lns and mobile and not ses.anulat():
        _etapa(ses, "lns")
        curent, ev, statistici = _lns(inst, ses, curent, ev, set(mobile), blocari_timp, blocari_sala, referinta)
        etape.append({"etapa": "lns", **statistici})

    stare = "anulat" if ses.anulat() else "ok"
    mesaj = "rulare anulată; se păstrează cea mai bună soluție găsită" if stare == "anulat" else "orar generat"
    if not ev.valida:
        stare, mesaj = "partial", f"soluția are {len(ev.incalcari)} încălcări (vezi raportul)"
    ses.cost = ev.cost
    _etapa(ses, "gata")
    return Rezultat(stare, mesaj, plasari=curent, evaluare=ev, preverificari=pre, etape=etape)


# ---------------------------------------------------------------- reparare


def _implicate(inst: Instanta, ev: Evaluare, sol: dict[int, Plasare]) -> set[int]:
    """Activitățile implicate în încălcări, plus cele neplasate."""
    rez = {a for a in inst.acts if a not in sol}
    for i in ev.incalcari:
        rez.update(i.activitati)
    return rez


def _extinde(inst: Instanta, nucleu: set[int], mobile: set[int], tinta: int, rnd: random.Random) -> set[int]:
    """Nucleul plus activitățile care împart grupe sau profesori cu el, până la `tinta`."""
    atomi = set().union(*(inst.atomi_ocupati(inst.acts[a]) for a in nucleu)) if nucleu else set()
    for a in nucleu:
        act = inst.acts[a]
        if act.pachet is not None:
            atomi |= inst.pachete[act.pachet].tinte
    profi = {pr for a in nucleu for pr in inst.acts[a].ids_profi}
    vecini = [
        a.id for a in inst.acts.values()
        if a.id in mobile and a.id not in nucleu and (inst.atomi_ocupati(a) & atomi or profi.intersection(a.ids_profi))
    ]
    rnd.shuffle(vecini)
    return (nucleu & mobile) | set(vecini[: max(0, tinta - len(nucleu))])


def _repara(
    inst: Instanta,
    ses: Sesiune,
    sol: dict[int, Plasare],
    ev: Evaluare,
    mobile: set[int],
    fixe: dict[int, Plasare],
    referinta: dict[int, Plasare] | None,
    buget: float,
) -> tuple[dict[int, Plasare], Evaluare, dict]:
    """Re-rezolvă local, cu CP-SAT, vecinătatea încălcărilor, lărgind-o până dispar."""
    rnd = random.Random(ses.saminta)
    termen = time.monotonic() + buget
    tinta, iteratii = 60, 0
    while not ev.valida and time.monotonic() < termen and not ses.anulat():
        iteratii += 1
        liber = _extinde(inst, _implicate(inst, ev, sol), mobile, tinta, rnd)
        fixe_l = {a: p for a, p in sol.items() if a not in liber}
        fixe_l.update(fixe)
        model = ModelOrar(inst, fixe=fixe_l, cu_sali=False, referinta=referinta)
        model.hint(sol)
        _st, _solver, nou = ruleaza(model, ses, min(30.0, max(2.0, termen - time.monotonic())), raporteaza_cost=False)
        if nou is not None:
            ev_nou = evalueaza(inst, nou, cu_sali=False, referinta=referinta)
            if (len(ev_nou.incalcari), ev_nou.cost) <= (len(ev.incalcari), ev.cost) or len(nou) > len(sol):
                sol, ev = nou, ev_nou
                if ev.valida:
                    ses.cost = ev.cost
                    ses.istoric.append((round(ses.scurs(), 1), ev.cost))
        tinta = min(len(mobile), int(tinta * 1.5))
    return sol, ev, {"iteratii": iteratii, "incalcari": len(ev.incalcari), "cost": ev.cost}


# ---------------------------------------------------------------- LNS


def _vecinatate(inst: Instanta, rnd: random.Random, mobile: set[int], curent: dict[int, Plasare], tinta: int) -> set[int]:
    fel = rnd.choice(("atomi", "atomi", "profesor", "zi"))
    ales: set[int] = set()
    if fel == "atomi" and inst.atomi:
        atomi = list(inst.atomi)
        while len(ales) < tinta:
            at = rnd.choice(atomi)
            ales |= {a.id for a in inst.acts.values() if at in inst.atomi_ocupati(a)} & mobile
            if len(atomi) < 2:
                break
            if rnd.random() < 0.2:
                break
    elif fel == "profesor" and inst.profesori:
        profi = list(inst.profesori)
        for _ in range(10):
            p = rnd.choice(profi)
            ales |= {a.id for a in inst.acts_profesor(p)} & mobile
            if len(ales) >= tinta // 2:
                break
    else:
        d = rnd.randrange(5)
        pe_zi = [a for a, p in curent.items() if p.zi == d and a in mobile]
        rnd.shuffle(pe_zi)
        ales = set(pe_zi[:tinta])
    if not ales:
        ales = set(rnd.sample(sorted(mobile), min(tinta, len(mobile))))
    return ales


def _lns(
    inst: Instanta,
    ses: Sesiune,
    curent: dict[int, Plasare],
    ev: Evaluare,
    mobile: set[int],
    blocari_timp: dict[int, Plasare],
    blocari_sala: dict[int, int],
    referinta: dict[int, Plasare] | None,
) -> tuple[dict[int, Plasare], Evaluare, dict]:
    rnd = random.Random(ses.saminta)
    iteratii = imbunatatiri = 0
    tinta = 30
    while ses.ramas() > 3 and not ses.anulat():
        iteratii += 1
        liber = _vecinatate(inst, rnd, mobile, curent, tinta)
        fixe = {a: Plasare(*p.timp()) for a, p in curent.items() if a not in liber}
        fixe.update({a: Plasare(*p.timp()) for a, p in blocari_timp.items()})
        sali_fixe = {a: p.sala for a, p in curent.items() if a not in liber and p.sala is not None}
        sali_fixe.update(blocari_sala)
        model = ModelOrar(inst, fixe=fixe, sali_fixe=sali_fixe, cu_sali=True, referinta=referinta)
        model.hint(curent)
        _status, _solver, sol = ruleaza(model, ses, min(6.0, ses.ramas() - 1), raporteaza_cost=False)
        if sol is None:
            tinta = max(15, int(tinta * 0.8))
            continue
        ev_nou = evalueaza(inst, sol, cu_sali=True, referinta=referinta)
        if ev_nou.valida and ev_nou.cost < ev.cost:
            curent, ev = sol, ev_nou
            imbunatatiri += 1
            ses.cost = ev.cost
            ses.istoric.append((round(ses.scurs(), 1), ev.cost))
            ses.raporteaza(lns={"iteratii": iteratii, "imbunatatiri": imbunatatiri})
        else:
            tinta = min(len(mobile), int(tinta * 1.1) + 1)
    return curent, ev, {"iteratii": iteratii, "imbunatatiri": imbunatatiri}
