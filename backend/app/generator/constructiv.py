"""Euristica constructivă: un orar inițial în câteva secunde, ca punct de pornire pentru CP-SAT
(indiciu) și pentru LNS.

Plasează activitățile pe rând, cele mai greu de plasat întâi (multe grupe, profesor încărcat, ore
lungi), fiecare în intervalul permis care strică cel mai puțin: ferestre noi pentru grupe și
profesor, ore la margine, zile noi. Respectă suprapunerile, disponibilitatea, limitele zilnice și
numărul de săli pe categorii. Ce nu încape rămâne neplasat; solverul completează."""
from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable

from .instanta import NR_ORE, NR_ZILE, ORE, Act, Instanta, Plasare


def _ferestre(rand: list[int]) -> int:
    ocupate = [i for i, v in enumerate(rand) if v]
    return ocupate[-1] - ocupate[0] + 1 - len(ocupate) if ocupate else 0


def _cel_mai_lung(rand: list[int]) -> int:
    best = cur = 0
    for v in rand:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def construieste(
    inst: Instanta, *, fixe: dict[int, Plasare] | None = None, saminta: int = 0
) -> tuple[dict[int, Plasare], list[int]]:
    cfg = inst.config
    rnd = random.Random(saminta)
    par_strat = {s.id: s.paritate for s in inst.straturi}
    # ocupări: (resursă, strat, zi, oră) → număr; resursa: ("a", atom) / ("p", prof) / ("k", pachet)
    ocup: dict[tuple, int] = defaultdict(int)
    cat: dict[tuple, int] = defaultdict(int)
    # rândurile pe plan pentru scor și limite: (resursă, paritate, zi) → listă de 12
    randuri: dict[tuple, list[int]] = defaultdict(lambda: [0] * NR_ORE)
    zile_folosite: dict[tuple, set[int]] = defaultdict(set)
    # opționalele cu o singură instanță se comportă ca obligatorii pentru ținte (ca în model)
    unice = {ids[0]: tinte for tinte, ids, _e in inst.grupuri_acces if len(ids) == 1}
    # opționalele cu mai multe instanțe: fiecare țintă trebuie să prindă măcar una
    grup_instanta: dict[int, tuple[frozenset[int], list[int]]] = {}
    for tinte, ids, _e in inst.grupuri_acces:
        if len(ids) > 1:
            for i in ids:
                grup_instanta[i] = (tinte, ids)
    acoperite: dict[int, set[int]] = defaultdict(set)  # id-ul primei instanțe → atomi acoperiți

    def libere_pentru(a: Act, d: int, h: int, p: str | None, atomi: Iterable[int]) -> set[int]:
        straturi = inst.straturi_act(a, p)
        return {
            at for at in atomi
            if all(not ocup[("A", at, s, d, t)] for s in straturi for t in range(h, h + a.durata))
        }

    def resurse(a: Act) -> tuple[list[tuple], list[tuple]]:
        """(resurse exclusive, resurse-jeton de pachet)."""
        excl = [("a", at) for at in a.atomi]
        if a.id in unice:
            excl += [("u", at) for at in unice[a.id]]
        jet = []
        if a.pachet is not None and a.curs:
            pach = inst.pachete[a.pachet]
            if pach.alegeri == 1:
                jet.append(("k", a.pachet))
            else:
                excl.append(("kk", a.pachet))
        return excl, jet

    def atomi_resursa(r: tuple) -> list[int]:
        if r[0] in ("a", "u"):
            return [r[1]]
        if r[0] in ("k", "kk"):
            return list(inst.pachete[r[1]].tinte)
        return []

    def liber(a: Act, d: int, h: int, p: str | None) -> bool:
        excl, jet = resurse(a)
        straturi = inst.straturi_act(a, p)
        for s in straturi:
            # profesorii sunt ocupați doar în straturile săptămânilor lor
            profi = [("p", pr) for pr in inst.profi_strat(a, s)]
            for t in range(h, h + a.durata):
                if any(ocup[(r, s, d, t)] for r in profi):
                    return False
                for r in excl:
                    if r[0] in ("a", "u", "kk"):
                        for at in atomi_resursa(r):
                            if ocup[("A", at, s, d, t)]:
                                return False
                    elif ocup[(r, s, d, t)]:
                        return False
                for r in jet:
                    # jetonul pachetului poate fi împărțit doar cu alte cursuri ale aceluiași pachet
                    for at in atomi_resursa(r):
                        n = ocup[("A", at, s, d, t)]
                        if n and not (n == 1 and ocup[("J", r[1], at, s, d, t)]):
                            return False
                if inst.foloseste_sala(a):
                    c = inst.categorie_efectiva(a)
                    if c != "extern" and cat[(c, s, d, t)] >= len(inst.sali_categorie.get(c, [])):
                        return False
                    if a.sala_fixa is not None and ocup[(("f", a.sala_fixa), s, d, t)]:
                        return False
        # limitele zilnice (obligatorii și cursurile de pachet, ca în model)
        for at in inst.atomi_ocupati(a):
            for par in {par_strat[s] for s in straturi}:
                rand = list(randuri[(("a", at), par, d)])
                for t in range(h, h + a.durata):
                    rand[t - ORE[0]] = 1
                if sum(rand) > cfg.max_ore_zi or _cel_mai_lung(rand) > cfg.max_ore_legate:
                    return False
        return True

    def scor(a: Act, d: int, h: int, p: str | None) -> float:
        straturi = inst.straturi_act(a, p)
        planuri = {par_strat[s] for s in straturi}
        cost = 0.0
        tinte: list[tuple[tuple, int]] = [(("a", at), inst.atomi[at].coef) for at in inst.atomi_ocupati(a) if at in inst.atomi]
        tinte += [(("p", pr), 1) for pr in a.ids_profi]
        for r, coef in tinte:
            for par in planuri:
                rand = randuri[(r, par, d)]
                inainte = _ferestre(rand)
                nou = list(rand)
                for t in range(h, h + a.durata):
                    nou[t - ORE[0]] = 1
                cost += coef * (_ferestre(nou) - inainte) * (10 if r[0] == "a" else 3)
            if d not in zile_folosite[r]:
                cost += coef * (6 if r[0] == "a" else 3)
                if r[0] == "a" and d in (0, NR_ZILE - 1):
                    cost += coef * 4  # păstrează luni/vineri libere
        cost += sum(2 for t in range(h, h + a.durata) if t == ORE[0] or t >= 18)
        if a.id in grup_instanta:
            tinte, ids = grup_instanta[a.id]
            ramase = set(tinte) - acoperite[ids[0]]
            cost -= 40 * len(libere_pentru(a, d, h, p, ramase))
        return cost + rnd.random()

    def plaseaza(a: Act, pl: Plasare) -> None:
        excl, jet = resurse(a)
        for s in inst.straturi_act(a, pl.paritate):
            profi = [("p", pr) for pr in inst.profi_strat(a, s)]
            for t in range(pl.ora, pl.ora + a.durata):
                for r in profi:
                    ocup[(r, s, pl.zi, t)] += 1
                for r in excl:
                    if r[0] in ("a", "u", "kk"):
                        for at in atomi_resursa(r):
                            ocup[("A", at, s, pl.zi, t)] += 1
                    else:
                        ocup[(r, s, pl.zi, t)] += 1
                for r in jet:
                    for at in atomi_resursa(r):
                        if not ocup[("J", r[1], at, s, pl.zi, t)]:
                            ocup[("A", at, s, pl.zi, t)] += 1
                        ocup[("J", r[1], at, s, pl.zi, t)] += 1
                if inst.foloseste_sala(a):
                    cat[(inst.categorie_efectiva(a), s, pl.zi, t)] += 1
                    if a.sala_fixa is not None:
                        ocup[(("f", a.sala_fixa), s, pl.zi, t)] += 1
        planuri = {par_strat[s] for s in inst.straturi_act(a, pl.paritate)}
        tinte = [("a", at) for at in inst.atomi_ocupati(a)]
        tinte += [("p", pr) for pr in a.ids_profi]
        for r in tinte:
            zile_folosite[r].add(pl.zi)
            for par in planuri:
                for t in range(pl.ora, pl.ora + a.durata):
                    randuri[(r, par, pl.zi)][t - ORE[0]] = 1
        # limitele zilnice se verifică pe rândurile obligatorii; jetoanele intră și ele în rând
        for at in (inst.pachete[a.pachet].tinte if a.pachet is not None and a.curs else ()):
            for par in planuri:
                for t in range(pl.ora, pl.ora + a.durata):
                    randuri[(("a", at), par, pl.zi)][t - ORE[0]] = 1

    rez: dict[int, Plasare] = {}
    for aid, pl in (fixe or {}).items():
        if aid in inst.acts:
            plaseaza(inst.acts[aid], pl)
            rez[aid] = pl

    incarcare_prof: dict[int, int] = defaultdict(int)
    for a in inst.acts.values():
        for pr in a.ids_profi:
            incarcare_prof[pr] += a.durata

    def dificultate(a: Act) -> tuple:
        n_atomi = len(inst.atomi_ocupati(a)) + (len(inst.pachete[a.pachet].tinte) if a.id in unice and a.pachet else 0)
        return (
            -(a.sala_fixa is not None),
            -n_atomi,
            -max((incarcare_prof[pr] for pr in a.ids_profi), default=0),
            -a.durata,
            a.bisapt,
            rnd.random(),
        )

    neplasate: list[int] = []
    for a in sorted((a for a in inst.acts.values() if a.id not in rez), key=dificultate):
        candidati = [
            (d, h, p) for d, h, p in inst.domeniu(a) if inst.disponibil(a, d, h) and liber(a, d, h, p)
        ]
        if not candidati:
            neplasate.append(a.id)
            continue
        d, h, p = min(candidati, key=lambda k: scor(a, *k))
        pl = Plasare(d, h, p)
        if a.id in grup_instanta:
            tinte, ids = grup_instanta[a.id]
            acoperite[ids[0]] |= libere_pentru(a, d, h, p, tinte)
        plaseaza(a, pl)
        rez[a.id] = pl
    return rez, neplasate
