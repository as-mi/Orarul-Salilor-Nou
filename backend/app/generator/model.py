"""Constructorul modelului CP-SAT.

Același constructor servește trei etape:
- **timp** (`cu_sali=False`): ziua, ora și paritatea fiecărei activități; sălile intră doar ca
  numărători pe categorii (condiția lui Hall pe capacități imbricate);
- **săli** (`cu_sali=True`, toate timpii fixați): atribuirea sălilor;
- **integrat / vecinătate** (`cu_sali=True`, o parte din timpi liberi): LNS și re-optimizarea.

Activitățile din `fixe` sunt constante (nu primesc variabile), deci o vecinătate mică dă un model
mic. Variabile:
- `x[a,k]`: activitatea `a` ia plasarea `k = (zi, oră, paritate)` din domeniul ei;
- `y[a,r]`: activitatea `a` stă în sala `r` (doar cu `cu_sali`);
- `b[...]`: ocuparea unui atom / profesor pe (paritate, zi, oră), din care se calculează
  ferestrele, zilele libere și echilibrul.

Modul `asumptii` pune fiecare familie de constrângeri relaxabile sub un literal, pentru nucleul
de conflict; modul elastic (din configurare) le transformă în penalizări mari."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ortools.sat.python import cp_model

from .instanta import (
    FAMILII, NR_ORE, NR_ZILE, ORE, PARITATI, PENALIZARE_ELASTIC, Act, Instanta, Plasare,
)

Lit = cp_model.IntVar


@dataclass
class Celula:
    const: int = 0
    lits: list | None = None

    def adauga(self, lit: Lit | None) -> None:
        if lit is None:
            self.const += 1
        else:
            if self.lits is None:
                self.lits = []
            self.lits.append(lit)

    @property
    def variabile(self) -> list:
        return self.lits or []


def _idx(d: int, h: int) -> int:
    return d * NR_ORE + h - ORE[0]


class ModelOrar:
    def __init__(
        self,
        inst: Instanta,
        *,
        fixe: dict[int, Plasare] | None = None,
        sali_fixe: dict[int, int] | None = None,
        cu_sali: bool = False,
        referinta: dict[int, Plasare] | None = None,
        asumptii: bool = False,
        blocari: dict[int, Plasare] | None = None,
    ) -> None:
        self.inst = inst
        self.cfg = inst.config
        self.m = cp_model.CpModel()
        self.fixe = dict(fixe or {})
        self.sali_fixe = dict(sali_fixe or {})
        self.cu_sali = cu_sali
        self.referinta = referinta
        self.asumptii = asumptii
        self.blocari = dict(blocari or {})
        self.imposibile: list[int] = []  # activități fără nicio plasare permisă
        self.x: dict[int, list[tuple[tuple[int, int, str | None], Lit]]] = {}
        self.y: dict[int, dict[int, Lit]] = {}
        self.termeni: dict[str, list] = defaultdict(list)
        self.constante: dict[str, int] = defaultdict(int)
        self.literali: dict[int, tuple[str, object, str]] = {}  # index → (familie, entitate, descriere)
        self._lit_cache: dict[tuple[str, object], Lit] = {}
        self._start: dict[int, object] = {}
        self._construieste()

    # ------------------------------------------------------------------ utilitare

    def _bool_or(self, lits: list[Lit], nume: str = "") -> Lit:
        """Un literal egal cu OR(lits)."""
        if len(lits) == 1:
            return lits[0]
        b = self.m.NewBoolVar(nume)
        for lit in lits:
            self.m.AddImplication(lit, b)
        self.m.AddBoolOr(lits).OnlyEnforceIf(b)
        return b

    def _sau(self, valori: Iterable) -> object:
        """OR peste 0/1/literali: întoarce 0, 1 sau un literal."""
        lits = []
        for v in valori:
            if isinstance(v, int):
                if v:
                    return 1
            else:
                lits.append(v)
        lits = list({lit.Index(): lit for lit in lits}.values())
        if not lits:
            return 0
        return self._bool_or(lits)

    def _suma(self, valori: list) -> object:
        """Suma unor 0/1/literali despre care știm că e ≤ 1: întoarce 0, 1 sau un literal."""
        if any(isinstance(v, int) and v for v in valori):
            return 1
        lits = list({v.Index(): v for v in valori if not isinstance(v, int)}.values())
        if not lits:
            return 0
        if len(lits) == 1:
            return lits[0]
        b = self.m.NewBoolVar("b")
        self.m.Add(b == sum(lits))
        return b

    def _celula_unica(self, cel: Celula) -> Celula:
        """Impune „cel mult o activitate” pe celulă și o reduce la o constantă sau un literal."""
        if cel.const > 1:
            self.m.AddBoolOr([])
            return Celula(1)
        if cel.const == 1:
            if cel.lits:
                self.m.Add(sum(cel.lits) == 0)
            return Celula(1)
        v = self._suma(cel.variabile)
        if isinstance(v, int):
            return Celula(v)
        return Celula(0, [v])

    def lit(self, familie: str, entitate: object, descriere: str) -> Lit | None:
        """Literalul de activare al unei familii (doar în modul asumptii)."""
        if not self.asumptii:
            return None
        cheie = (familie, entitate)
        if cheie not in self._lit_cache:
            v = self.m.NewBoolVar(f"as_{familie}_{entitate}")
            self._lit_cache[cheie] = v
            self.literali[v.Index()] = (familie, entitate, descriere)
        return self._lit_cache[cheie]

    def _impune(self, ct: cp_model.Constraint, familie: str, entitate: object, descriere: str) -> None:
        lit = self.lit(familie, entitate, descriere)
        if lit is not None:
            ct.OnlyEnforceIf(lit)

    def _elastic(self, familie: str) -> bool:
        return familie in self.cfg.elastic and not self.asumptii

    def start(self, aid: int) -> object:
        """Indicele de început în săptămână (zi*12 + oră-8), constantă sau expresie."""
        if aid in self._start:
            return self._start[aid]
        if aid in self.fixe:
            p = self.fixe[aid]
            v: object = _idx(p.zi, p.ora)
        else:
            v = self.m.NewIntVar(0, NR_ZILE * NR_ORE - 1, f"st_{aid}")
            self.m.Add(v == sum(_idx(d, h) * var for (d, h, _p), var in self.x[aid]))
        self._start[aid] = v
        return v

    # ------------------------------------------------------------------ construcție

    def _construieste(self) -> None:
        inst, cfg, m = self.inst, self.cfg, self.m
        self._paritate_strat = {s.id: s.paritate for s in inst.straturi}
        indisp_permise = self._elastic("disponibilitate") or self.asumptii

        # 1. variabilele de timp
        for a in inst.acts.values():
            if a.id in self.fixe:
                continue
            dom = []
            for d, h, p in inst.domeniu(a):
                disp = inst.disponibil(a, d, h)
                if not disp and not indisp_permise:
                    continue
                dom.append(((d, h, p), disp))
            if not dom:
                self.imposibile.append(a.id)
                m.AddBoolOr([])  # model imposibil; preverificările explică de ce
                self.x[a.id] = []
                continue
            vars_ = []
            for (d, h, p), disp in dom:
                v = m.NewBoolVar(f"x_{a.id}_{d}_{h}_{p}")
                vars_.append(((d, h, p), v))
                if not disp:
                    ind = inst.ore_indisponibile(a, d, h)
                    if self.asumptii:
                        for pr in ind:
                            prof = inst.profesori.get(pr)
                            m.Add(v == 0).OnlyEnforceIf(
                                self.lit("disponibilitate", pr, f"disponibilitatea lui {prof.nume if prof else '?'}")
                            )
                    else:
                        self.termeni["elastic_disponibilitate"].append(PENALIZARE_ELASTIC * sum(ind.values()) * v)
                # preferințele: ora 8, orele 18-20 și orele nepreferate ale profesorilor
                n = sum((t == ORE[0] or t >= 18) + inst.nepreferate(a, d, t) for t in range(h, h + a.durata))
                if n:
                    self.termeni["preferinte"].append(cfg.w("preferinte") * n * v)
            m.AddExactlyOne(v for _k, v in vars_)
            self.x[a.id] = vars_
            if self.asumptii and a.id in self.blocari:
                b = self.blocari[a.id]
                tinta = [v for k, v in vars_ if k == b.timp()]
                ct = m.AddBoolOr(tinta) if tinta else m.AddBoolOr([])
                self._impune(ct, "blocari", a.id, f"blocarea „{a.materie} ({a.tip}) · {a.eticheta}”")

        for aid, p in self.fixe.items():
            a = inst.acts[aid]
            n = sum((t == ORE[0] or t >= 18) + inst.nepreferate(a, p.zi, t) for t in range(p.ora, p.ora + a.durata))
            self.constante["preferinte"] += cfg.w("preferinte") * n

        # 2. ocupările pe celule (strat, zi, oră)
        oblig: dict[int, dict[tuple, Celula]] = defaultdict(lambda: defaultdict(Celula))
        cursuri_pachet: dict[int, dict[tuple, Celula]] = defaultdict(lambda: defaultdict(Celula))
        prof_occ: dict[int, dict[tuple, Celula]] = defaultdict(lambda: defaultdict(Celula))
        cat_occ: dict[str, dict[tuple, list]] = defaultdict(lambda: defaultdict(list))
        fixa_occ: dict[int, dict[tuple, Celula]] = defaultdict(lambda: defaultdict(Celula))

        def intrari(a: Act) -> list[tuple[tuple[int, int, str | None], Lit | None]]:
            if a.id in self.fixe:
                return [(self.fixe[a.id].timp(), None)]
            return self.x[a.id]

        for a in inst.acts.values():
            foloseste = inst.foloseste_sala(a)
            cat = inst.categorie_efectiva(a)
            for (d, h, p), v in intrari(a):
                for s in inst.straturi_act(a, p):
                    profi = inst.profi_strat(a, s)
                    for t in range(h, h + a.durata):
                        c = (s, d, t)
                        for at in a.atomi:
                            oblig[at][c].adauga(v)
                        if a.pachet is not None and a.curs:
                            cursuri_pachet[a.pachet][c].adauga(v)
                        for pr in profi:
                            prof_occ[pr][c].adauga(v)
                        if foloseste:
                            cat_occ[cat][c].append((v, a.studenti))
                            if a.sala_fixa is not None:
                                fixa_occ[a.sala_fixa][c].adauga(v)

        # 3. profesori: fără suprapuneri; fiecare celulă devine un singur literal (suma ≤ 1)
        for pr in list(prof_occ):
            prof_occ[pr] = {c: self._celula_unica(cel) for c, cel in prof_occ[pr].items()}

        # 4. pachete: jetonul de curs (alegeri = 1) sau cursuri disjuncte (alegeri > 1)
        jeton: dict[int, dict[tuple, Celula]] = {}
        for pid, celule in cursuri_pachet.items():
            pach = inst.pachete[pid]
            jeton[pid] = {}
            for c, cel in celule.items():
                j = Celula()
                if pach.alegeri == 1:
                    val = 1 if cel.const else self._sau(cel.variabile)
                    if isinstance(val, int):
                        j.const = val
                    else:
                        j.lits = [val]
                else:
                    if cel.lits and cel.const + len(cel.lits) > 1:
                        m.Add(cel.const + sum(cel.lits) <= 1)
                    j.const = cel.const
                    j.lits = list(cel.variabile)
                jeton[pid][c] = j

        # 5. atomi: obligatorii + jetoanele pachetelor-țintă, cel mult una pe celulă.
        # Un opțional cu o singură instanță de seminar/laborator trebuie să fie accesibil tuturor
        # țintelor, deci intră direct în suma lor (mai ieftin decât formularea generală din 9).
        self._acces_pliat = (
            "acces_optionale" not in cfg.dezactivate and not self.asumptii and not self._elastic("acces_optionale")
        )
        pliate: dict[int, dict[tuple, Celula]] = defaultdict(lambda: defaultdict(Celula))
        if self._acces_pliat:
            for tinte, ids, _et in inst.grupuri_acces:
                if len(ids) != 1:
                    continue
                l_act = inst.acts[ids[0]]
                for (d, h, p), v in intrari(l_act):
                    for s in inst.straturi_act(l_act, p):
                        for t in range(h, h + l_act.durata):
                            for at in tinte:
                                pliate[at][(s, d, t)].adauga(v)
        atom_occ: dict[int, dict[tuple, Celula]] = {}
        for at in inst.atomi:
            celule: dict[tuple, Celula] = {}
            for c, cel in oblig.get(at, {}).items():
                celule[c] = Celula(cel.const, list(cel.variabile))
            for pid in inst.pachete_atom.get(at, []):
                for c, j in jeton.get(pid, {}).items():
                    tinta = celule.setdefault(c, Celula())
                    tinta.const += j.const
                    tinta.lits = tinta.variabile + j.variabile
            celule = {c: self._celula_unica(cel) for c, cel in celule.items()}
            for c, ex in pliate.get(at, {}).items():
                cel = celule.get(c, Celula())
                const = cel.const + ex.const
                lits = cel.variabile + ex.variabile
                if const > 1:
                    m.AddBoolOr([])
                elif lits and const + len(lits) > 1:
                    m.Add(const + sum(lits) <= 1)
            if celule:
                atom_occ[at] = celule

        # 6. săli pe categorii (Hall pe capacități imbricate), săli fixe, sala de rezervă
        for cat, celule in cat_occ.items():
            if cat == "extern":
                continue
            sali = inst.sali_categorie.get(cat, [])
            for (s, d, t), lista in celule.items():
                lits = [v for v, _n in lista if v is not None]
                const = sum(1 for v, _n in lista if v is None)
                if not lits:
                    if const > len(sali):
                        self._impune(m.AddBoolOr([]), "capacitate", cat, f"numărul sălilor de tip {cat}")
                    if len(sali) >= 2 and const >= len(sali):
                        self.constante["sala_rezerva"] += cfg.w("sala_rezerva")
                    continue
                self._impune(m.Add(const + sum(lits) <= len(sali)), "capacitate", cat, f"numărul sălilor de tip {cat}")
                for v_prag in sorted({n for _v, n in lista if n is not None}):
                    n_sal = sum(1 for x in sali if x.capacitate is None or x.capacitate >= v_prag)
                    sel = [v for v, n in lista if n is not None and n >= v_prag]
                    lv = [v for v in sel if v is not None]
                    cv = len(sel) - len(lv)
                    if n_sal < len(sali) and lv:
                        self._impune(
                            m.Add(cv + sum(lv) <= n_sal), "capacitate", cat, f"capacitatea sălilor de tip {cat}"
                        )
                if len(sali) >= 2:
                    nr = m.NewBoolVar("rez")
                    m.Add(const + sum(lits) <= len(sali) - 1 + nr)
                    self.termeni["sala_rezerva"].append(cfg.w("sala_rezerva") * nr)
        for celule in fixa_occ.values():
            for cel in celule.values():
                if cel.lits and cel.const + len(cel.lits) > 1:
                    m.Add(cel.const + sum(cel.lits) <= 1)

        # 7. ocuparea pe plan (paritate, zi, oră): atomi și profesori
        straturi_pe_plan = {par: len(inst.straturi_paritate[par]) for par in PARITATI}

        def randuri(celule: dict[tuple, Celula]) -> dict[str, list[list[object]]]:
            """b[par][zi][oră]. Cu un singur strat pe plan, suma celulei e deja ≤ 1, deci b e chiar
            suma (o egalitate, nu câte o implicație pe literal). Două planuri identice (resursă fără
            activități bisăptămânale) sunt același obiect, ca restul să le trateze o singură dată."""
            pe_cel: dict[tuple, list] = defaultdict(list)
            for (s_, d, t), cel in celule.items():
                par = self._paritate_strat[s_]
                if cel.const:
                    pe_cel[(par, d, t)].append(1)
                pe_cel[(par, d, t)].extend(cel.variabile)

            def semn(par: str) -> tuple:
                return tuple(
                    (any(isinstance(v, int) for v in pe_cel.get((par, d, t), [])), frozenset(v.Index() for v in pe_cel.get((par, d, t), []) if not isinstance(v, int)))
                    for d in range(NR_ZILE)
                    for t in ORE
                )

            def plan(par: str) -> list[list[object]]:
                if straturi_pe_plan[par] == 1:
                    return [[self._suma(pe_cel.get((par, d, t), [])) for t in ORE] for d in range(NR_ZILE)]
                return [[self._sau(pe_cel.get((par, d, t), [])) for t in ORE] for d in range(NR_ZILE)]

            si = plan(PARITATI[0])
            sp = si if semn(PARITATI[0]) == semn(PARITATI[1]) else plan(PARITATI[1])
            return {PARITATI[0]: si, PARITATI[1]: sp}

        libere_mijloc: list[list] = [[], [], []]
        for at, celule in atom_occ.items():
            atom = inst.atomi[at]
            b = randuri(celule)
            self._limite_zilnice(at, atom.nume, b)
            self._ferestre(b, cfg.w("ferestre") * atom.coef, "ferestre")
            zile = [self._sau([b[p][d][t] for p in PARITATI for t in range(NR_ORE)]) for d in range(NR_ZILE)]
            self._zi_libera(zile, cfg.w("zi_libera") * atom.coef)
            for i, d in enumerate((1, 2, 3)):
                libere_mijloc[i].append(atom.coef * (1 - zile[d]))
            self._echilibru(b, zile, cfg.w("echilibru") * atom.coef)
        if any(libere_mijloc):
            sume = [sum(x) for x in libere_mijloc]
            total = sum(inst.atomi[at].coef for at in atom_occ)
            mx = m.NewIntVar(0, total, "lib_max")
            mn = m.NewIntVar(0, total, "lib_min")
            for s_ in sume:
                m.Add(mx >= s_)
                m.Add(mn <= s_)
            self.termeni["zile_libere_uniforme"].append(cfg.w("zile_libere_uniforme") * (mx - mn))

        for pr, celule in prof_occ.items():
            prof = inst.profesori.get(pr)
            b = randuri(celule)
            self._ferestre(b, cfg.w("ferestre_profesori"), "ferestre_profesori")
            for d in range(NR_ZILE):
                z = self._sau([b[p][d][t] for p in PARITATI for t in range(NR_ORE)])
                coef = cfg.w("zile_profesori") * (prof.coef_zile if prof else 1)
                if isinstance(z, int):
                    self.constante["zile_profesori"] += coef * z
                else:
                    self.termeni["zile_profesori"].append(coef * z)

        # 8. precedența curs → aplicație
        for c, e in inst.perechi_precedenta:
            if c in self.fixe and e in self.fixe:
                if _idx(self.fixe[e].zi, self.fixe[e].ora) < _idx(self.fixe[c].zi, self.fixe[c].ora):
                    self.constante["precedenta"] += cfg.w("precedenta")
                continue
            if not self.x.get(c, True) or not self.x.get(e, True):
                continue
            viol = m.NewBoolVar(f"prec_{c}_{e}")
            m.Add(self.start(e) >= self.start(c)).OnlyEnforceIf(viol.Not())
            self.termeni["precedenta"].append(cfg.w("precedenta") * viol)

        # 9. accesul la opționale
        if "acces_optionale" not in cfg.dezactivate:
            self._acces_optionale(oblig)

        # 10. stabilitatea față de referință
        if self.referinta is not None:
            w = cfg.w("stabilitate")
            for aid, vars_ in self.x.items():
                ref = self.referinta.get(aid)
                if ref is None:
                    continue
                tinta = [v for k, v in vars_ if k == ref.timp()]
                if tinta:
                    self.termeni["stabilitate"].append(w * (1 - tinta[0]))
                else:
                    self.constante["stabilitate"] += w

        # 11. sălile explicite
        if self.cu_sali:
            self._sali(atom_occ)

    # ------------------------------------------------------------------ componente

    @staticmethod
    def _planuri(b: dict[str, list[list[object]]]) -> list[tuple[str, int]]:
        """(plan, multiplicitate): planurile identice se tratează o dată, cu ponderea dublă."""
        if b[PARITATI[0]] is b[PARITATI[1]]:
            return [(PARITATI[0], 2)]
        return [(p, 1) for p in PARITATI]

    def _limite_zilnice(self, at: int, nume: str, b: dict[str, list[list[object]]]) -> None:
        cfg, m = self.cfg, self.m
        for par, _n in self._planuri(b):
            for d in range(NR_ZILE):
                rand = b[par][d]
                if not any(not isinstance(v, int) for v in rand):
                    continue  # constantă: verificatorul o raportează, preverificările o prind
                if self._elastic("ore_zi"):
                    sl = m.NewIntVar(0, NR_ORE, "sl_zi")
                    m.Add(sum(rand) <= cfg.max_ore_zi + sl)
                    self.termeni["elastic_ore_zi"].append(PENALIZARE_ELASTIC * sl)
                else:
                    self._impune(m.Add(sum(rand) <= cfg.max_ore_zi), "ore_zi", at, f"limita de ore pe zi la {nume}")
                k = cfg.max_ore_legate
                for t0 in range(NR_ORE - k):
                    fereastra = rand[t0 : t0 + k + 1]
                    if all(isinstance(v, int) for v in fereastra):
                        continue
                    if self._elastic("ore_legate"):
                        sl = m.NewBoolVar("sl_legate")
                        m.Add(sum(fereastra) <= k + sl)
                        self.termeni["elastic_ore_legate"].append(PENALIZARE_ELASTIC * sl)
                    else:
                        self._impune(
                            m.Add(sum(fereastra) <= k), "ore_legate", at, f"limita de ore legate la {nume}"
                        )

    def _ferestre(self, b: dict[str, list[list[object]]], coef: int, termen: str) -> None:
        """Ferestrele unui rând = (ultima - prima + 1) - ore ocupate, când rândul nu e gol."""
        m = self.m
        if not coef:
            return
        for par, mult in self._planuri(b):
            for d in range(NR_ZILE):
                rand = b[par][d]
                if all(isinstance(v, int) for v in rand):
                    ocupate = [i for i, v in enumerate(rand) if v]
                    if ocupate:
                        self.constante[termen] += mult * coef * (ocupate[-1] - ocupate[0] + 1 - len(ocupate))
                    continue
                prima = m.NewIntVar(0, NR_ORE - 1, "prima")
                ultima = m.NewIntVar(0, NR_ORE - 1, "ultima")
                orice = m.NewBoolVar("orice")
                for t, v in enumerate(rand):
                    if isinstance(v, int):
                        if v:
                            m.Add(prima <= t)
                            m.Add(ultima >= t)
                            m.Add(orice == 1)
                    else:
                        m.Add(prima <= t).OnlyEnforceIf(v)
                        m.Add(ultima >= t).OnlyEnforceIf(v)
                        m.AddImplication(v, orice)
                g = m.NewIntVar(0, NR_ORE, "fer")
                m.Add(g >= ultima - prima + 1 - sum(rand) - NR_ORE * (1 - orice))
                self.termeni[termen].append(mult * coef * g)

    def _zi_libera(self, zile: list[object], coef: int) -> None:
        """0 dacă e liberă luni sau vineri; coef dacă e liberă altă zi; 3·coef dacă nu e niciuna."""
        m = self.m
        if not coef:
            return
        libere = [1 - z for z in zile]
        if all(isinstance(v, int) for v in libere):
            orice = any(libere)
            lv = bool(libere[0] or libere[-1])
            self.constante["zi_libera"] += coef * (2 * (not orice) + (not lv))
            return
        orice = m.NewBoolVar("zi_lib")
        lv = m.NewBoolVar("zi_lib_lv")
        m.Add(orice <= sum(libere))
        m.Add(lv <= libere[0] + libere[-1])
        self.termeni["zi_libera"].append(coef * (2 * (1 - orice) + (1 - lv)))

    def _echilibru(self, b: dict[str, list[list[object]]], zile: list[object], coef: int) -> None:
        """max - min al orelor pe zi, doar pe zilele folosite."""
        m = self.m
        if not coef:
            return
        ore = [sum(b[p][d][t] for p in PARITATI for t in range(NR_ORE)) for d in range(NR_ZILE)]
        if all(isinstance(o, int) for o in ore) and all(isinstance(z, int) for z in zile):
            folosite = [o for o, z in zip(ore, zile, strict=True) if z]
            if folosite:
                self.constante["echilibru"] += coef * (max(folosite) - min(folosite))
            return
        sus = 2 * NR_ORE
        mx = m.NewIntVar(0, sus, "ech_max")
        mn = m.NewIntVar(0, sus, "ech_min")
        for o, z in zip(ore, zile, strict=True):
            m.Add(mx >= o)
            m.Add(mn <= o + sus * (1 - z))
        m.Add(mn <= mx)
        self.termeni["echilibru"].append(coef * (mx - mn))

    def _acces_optionale(self, oblig: dict[int, dict[tuple, Celula]]) -> None:
        """Fiecare atom-țintă are măcar o instanță (seminar/laborator) a fiecărui opțional fără
        suprapuneri cu orele lui obligatorii: ok[a,l] ∧ x[l,k] ⇒ ¬ocupat[a,c] pe celulele lui k.
        `ocupat[a,c]` e un singur literal pe celulă (suma obligatoriilor e deja ≤ 1)."""
        inst, m = self.inst, self.m
        ocupat: dict[tuple[int, tuple], object] = {}
        dupa_continut: dict[frozenset[int], object] = {}

        def ocup(at: int, c: tuple) -> object:
            cheie = (at, c)
            if cheie not in ocupat:
                cel = oblig.get(at, {}).get(c)
                if cel is None:
                    ocupat[cheie] = 0
                elif cel.const:
                    ocupat[cheie] = 1
                else:
                    continut = frozenset(v.Index() for v in cel.variabile)
                    if continut not in dupa_continut:
                        lits = list({v.Index(): v for v in cel.variabile}.values())
                        if len(lits) == 1:
                            dupa_continut[continut] = lits[0]
                        else:
                            v = m.NewBoolVar("ocupat")
                            m.Add(v == sum(lits))
                            dupa_continut[continut] = v
                    ocupat[cheie] = dupa_continut[continut]
            return ocupat[cheie]

        for tinte, ids, eticheta in inst.grupuri_acces:
            if self._acces_pliat and len(ids) == 1:
                continue  # tratat în suma atomilor
            for at in sorted(tinte):
                oks = []
                clauze: set[tuple[int, ...]] = set()
                for lid in ids:
                    l_act = inst.acts[lid]
                    intrari = [(self.fixe[lid].timp(), None)] if lid in self.fixe else self.x.get(lid, [])
                    if not intrari:
                        continue
                    ok = m.NewBoolVar(f"ok_{at}_{lid}")
                    for (d, h, p), v in intrari:
                        neg = [] if v is None else [v.Not()]
                        for s in inst.straturi_act(l_act, p):
                            for t in range(h, h + l_act.durata):
                                o = ocup(at, (s, d, t))
                                if isinstance(o, int) and not o:
                                    continue
                                lits = [ok.Not(), *neg] + ([] if isinstance(o, int) else [o.Not()])
                                cheie = tuple(sorted(x.Index() for x in lits))
                                if cheie not in clauze:
                                    clauze.add(cheie)
                                    m.AddBoolOr(lits)
                    oks.append(ok)
                nume = f"{inst.atomi[at].nume}: {eticheta}"
                if self._elastic("acces_optionale"):
                    viol = m.NewBoolVar("viol_acces")
                    m.AddBoolOr([*oks, viol])
                    self.termeni["elastic_acces_optionale"].append(PENALIZARE_ELASTIC * viol)
                else:
                    self._impune(m.AddBoolOr(oks), "acces_optionale", (at, tuple(ids)), f"accesul la {nume}")

    def _sali(self, atom_occ: dict[int, dict[tuple, Celula]]) -> None:
        inst, m, cfg = self.inst, self.m, self.cfg
        intervale: dict[tuple[int, int], list] = defaultdict(list)
        for a in inst.acts.values():
            if not inst.foloseste_sala(a):
                continue
            if a.id in self.sali_fixe and not self.asumptii:
                eligibile = [inst.sali[self.sali_fixe[a.id]]] if self.sali_fixe[a.id] in inst.sali else []
            else:
                eligibile = inst.sali_eligibile(a)
            if not eligibile:
                self.imposibile.append(a.id)
                m.AddBoolOr([])
                continue
            ys = {s.id: m.NewBoolVar(f"y_{a.id}_{s.id}") for s in eligibile}
            m.AddExactlyOne(ys.values())
            self.y[a.id] = ys
            if self.asumptii and a.id in self.sali_fixe and self.sali_fixe[a.id] in ys:
                self._impune(
                    m.AddBoolOr([ys[self.sali_fixe[a.id]]]), "blocari", a.id,
                    f"blocarea sălii pentru „{a.materie} · {a.eticheta}”",
                )
            if a.id in self.fixe:
                p = self.fixe[a.id]
                variante = [(inst.straturi_act(a, p.paritate), None)]
            elif a.bisapt:
                variante = []
                for par in inst.paritati_posibile(a):
                    vs = [v for (d, h, pp), v in self.x.get(a.id, []) if pp == par]
                    if not vs:
                        continue
                    lp = m.NewBoolVar(f"par_{a.id}_{par}")
                    m.Add(lp == sum(vs))
                    variante.append((inst.straturi_act(a, par), lp))
            else:
                variante = [(inst.straturi_act(a, None), None)]
            st = self.start(a.id)
            for rid, yv in ys.items():
                for straturi, lp in variante:
                    if lp is None:
                        prezenta = yv
                    else:
                        prezenta = m.NewBoolVar("pr")
                        m.AddBoolAnd([yv, lp]).OnlyEnforceIf(prezenta)
                        m.AddBoolOr([yv.Not(), lp.Not()]).OnlyEnforceIf(prezenta.Not())
                    iv = m.NewOptionalFixedSizeIntervalVar(st, a.durata, prezenta, f"iv_{a.id}_{rid}")
                    for s in straturi:
                        intervale[(rid, s)].append(iv)
            # stabilitatea sălii față de referință
            if self.referinta is not None:
                ref = self.referinta.get(a.id)
                if ref is not None and ref.sala is not None:
                    w = max(1, cfg.w("stabilitate") // 3)
                    if ref.sala in ys:
                        self.termeni["stabilitate"].append(w * (1 - ys[ref.sala]))
                    else:
                        self.constante["stabilitate"] += w
        for lista in intervale.values():
            if len(lista) > 1:
                m.AddNoOverlap(lista)

        # continuitatea spațială: doar între activități cu timpul fixat (etapa sălilor)
        w = cfg.w("continuitate")
        if not w:
            return
        corpuri = sorted({s.corp for s in inst.sali.values() if s.corp})
        if len(corpuri) < 2:
            return
        for at in atom_occ:
            per_zi: dict[tuple, list[tuple[int, int, int]]] = defaultdict(list)
            for aid, p in self.fixe.items():
                a = inst.acts[aid]
                if at not in a.atomi or aid not in self.y:
                    continue
                for s in inst.straturi_act(a, p.paritate):
                    per_zi[(self._paritate_strat[s], p.zi)].append((p.ora, p.ora + a.durata, aid))
            perechi = set()
            for lista in per_zi.values():
                for _h1, f1, a1 in lista:
                    for h2, _f2, a2 in lista:
                        if f1 == h2 and a1 != a2:
                            perechi.add((a1, a2))
            for a1, a2 in perechi:
                y1, y2 = self.y[a1], self.y[a2]
                cunoscut2 = sum(v for r, v in y2.items() if inst.sali[r].corp)
                dif = m.NewBoolVar("dif_corp")
                for k in corpuri:
                    in1 = sum(v for r, v in y1.items() if inst.sali[r].corp == k)
                    in2 = sum(v for r, v in y2.items() if inst.sali[r].corp == k)
                    if isinstance(in1, int) and in1 == 0:
                        continue
                    m.Add(dif >= in1 + cunoscut2 - in2 - 1)
                self.termeni["continuitate"].append(w * inst.atomi[at].coef * dif)

    # ------------------------------------------------------------------ rezolvare

    def obiectiv(self) -> None:
        tot = [e for lista in self.termeni.values() for e in lista]
        self.m.Minimize(sum(tot) + sum(self.constante.values()))

    def hint(self, plasari: dict[int, Plasare]) -> None:
        for aid, vars_ in self.x.items():
            p = plasari.get(aid)
            if p is None:
                continue
            for k, v in vars_:
                self.m.AddHint(v, 1 if k == p.timp() else 0)
        for aid, ys in self.y.items():
            p = plasari.get(aid)
            if p is None or p.sala is None:
                continue
            for r, v in ys.items():
                self.m.AddHint(v, 1 if r == p.sala else 0)

    def plasari(self, valoare: Callable[[Lit], int]) -> dict[int, Plasare]:
        rez: dict[int, Plasare] = {}
        for aid in self.inst.acts:
            if aid in self.fixe:
                d, h, p = self.fixe[aid].timp()
            else:
                ales = [k for k, v in self.x.get(aid, []) if valoare(v)]
                if not ales:
                    continue
                d, h, p = ales[0]
            sala = None
            if aid in self.y:
                sala = next((r for r, v in self.y[aid].items() if valoare(v)), None)
            elif self.inst.acts[aid].sala_fixa is not None:
                sala = self.inst.acts[aid].sala_fixa
            elif aid in self.sali_fixe:
                sala = self.sali_fixe[aid]
            rez[aid] = Plasare(d, h, p, sala)
        return rez

    def valori_termeni(self, valoare: Callable[[object], int]) -> dict[str, int]:
        """Valoarea fiecărui termen al obiectivului în soluția curentă (pentru teste și raport)."""
        rez: dict[str, int] = defaultdict(int)
        for k, v in self.constante.items():
            rez[k] += v
        for k, lista in self.termeni.items():
            for e in lista:
                rez[k] += int(valoare(e))
        return dict(rez)

    def statistici(self) -> dict:
        p = self.m.Proto()
        return {"variabile": len(p.variables), "constrangeri": len(p.constraints)}


def familie_eticheta(f: str) -> str:
    return FAMILII.get(f, f)
