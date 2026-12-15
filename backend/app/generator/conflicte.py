"""Al doilea nivel de diagnostic: nucleul de conflict (IIS).

Fiecare familie relaxabilă (disponibilitatea unui profesor, limita zilnică a unei grupe, accesul
la un opțional, capacitatea unei categorii de săli, o blocare) e pusă sub un literal-asumpție.
Când modelul e imposibil, CP-SAT întoarce o mulțime suficientă de asumpții; un filtru de
eliminare o micșorează până devine ireductibilă (fiecare element rămas e necesar)."""
from __future__ import annotations

import time
from collections.abc import Callable

from ortools.sat.python import cp_model

from .instanta import FAMILII, Instanta, Plasare
from .model import ModelOrar


def diagnosticheaza(
    inst: Instanta,
    *,
    fixe: dict[int, Plasare] | None = None,
    blocari_timp: dict[int, Plasare] | None = None,
    timp: float = 60,
    fire: int = 8,
    anulat: Callable[[], bool] | None = None,
) -> dict:
    t0 = time.monotonic()
    anulat = anulat or (lambda: False)
    model = ModelOrar(inst, fixe=fixe, cu_sali=False, asumptii=True, blocari=blocari_timp)
    literali = {v.Index(): v for v in model._lit_cache.values()}
    if not literali:
        return {"nucleu": [], "minim": True, "mesaj": "conflict între suprapuneri obligatorii, fără nicio familie relaxabilă implicată"}

    def solve(indici: list[int], limita: float) -> tuple[int, list[int]]:
        model.m.ClearAssumptions()
        model.m.AddAssumptions([literali[i] for i in indici])
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = max(1.0, limita)
        s.parameters.num_workers = fire
        st = s.Solve(model.m)
        nucleu = list(s.SufficientAssumptionsForInfeasibility()) if st == cp_model.INFEASIBLE else []
        return st, nucleu

    st, nucleu = solve(list(literali), timp * 0.5)
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {
            "nucleu": [],
            "minim": True,
            "mesaj": "constrângerile relaxabile pot fi satisfăcute împreună; imposibilitatea vine din plasările fixate sau din săli",
        }
    if st != cp_model.INFEASIBLE:
        return {"nucleu": [], "minim": False, "mesaj": "diagnosticul nu s-a terminat în timpul dat"}
    nucleu = [i for i in nucleu if i in literali] or list(literali)

    # filtrul de eliminare: scoate pe rând câte un element; dacă tot e imposibil, nu era necesar
    minim = True
    i = 0
    while i < len(nucleu):
        ramas = timp - (time.monotonic() - t0)
        if ramas < 2 or anulat():
            minim = False
            break
        proba = nucleu[:i] + nucleu[i + 1 :]
        st, nou = solve(proba, min(10.0, ramas))
        if st == cp_model.INFEASIBLE:
            # elementul i nu era necesar; nucleul nou (⊆ proba) păstrează ordinea, iar elementele
            # deja dovedite necesare rămân în el (orice submulțime imposibilă le conține)
            pastrate = set(x for x in nou if x in proba) or set(proba)
            nucleu = [x for x in nucleu if x in pastrate]
        else:
            if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                minim = False
            i += 1

    elemente = []
    for idx in nucleu:
        fam, ent, desc = model.literali[idx]
        elemente.append({"familie": fam, "eticheta": FAMILII.get(fam, fam), "descriere": desc, "entitate": str(ent)})
    elemente.sort(key=lambda e: (e["familie"], e["descriere"]))
    lista = "; ".join(e["descriere"] for e in elemente)
    return {
        "nucleu": elemente,
        "minim": minim,
        "mesaj": f"nu pot fi satisfăcute simultan: {lista}" if elemente else "conflict fără familii relaxabile",
    }
