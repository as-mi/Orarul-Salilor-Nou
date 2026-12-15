"""Verificatorul: încălcările constrângerilor hard și costul pe termeni pentru ORICE orar.

E scris independent de solver, direct pe definiții, și e autoritatea: orice soluție a solverului
trece prin el, iar costul raportat adminului e cel de aici. Termenii au aceeași definiție ca în
`model.py`, ca solverul să optimizeze exact ce raportăm."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .instanta import NR_ORE, NR_ZILE, ORE, PARITATI, ZILE, Act, Instanta, Plasare

ETICHETE_INCALCARI = {
    "neplasata": "Activitate neplasată",
    "grila": "În afara grilei",
    "studenti": "Suprapunere la studenți",
    "profesori": "Suprapunere la profesori",
    "sali": "Suprapunere în sală",
    "pachet": "Opționale suprapuse (pachet cu mai multe alegeri)",
    "disponibilitate": "În afara disponibilității profesorului",
    "fara_sala": "Fără sală",
    "sala_nepotrivita": "Sală nepotrivită (categorie sau capacitate)",
    "capacitate": "Prea puține săli libere",
    "ore_zi": "Prea multe ore pe zi",
    "ore_legate": "Prea multe ore legate",
    "acces_optionale": "Opțional inaccesibil",
}

ETICHETE_TERMENI = {
    "ferestre": "Ferestre (studenți)",
    "zi_libera": "Fără zi liberă (de preferat luni sau vineri)",
    "zile_libere_uniforme": "Zile libere nedistribuite uniform",
    "echilibru": "Încărcare zilnică inegală",
    "precedenta": "Seminar/laborator înaintea cursului",
    "ferestre_profesori": "Ferestre (profesori)",
    "zile_profesori": "Zile de venit (profesori)",
    "sala_rezerva": "Ore fără sală de rezervă",
    "preferinte": "Ore nepreferate",
    "continuitate": "Schimbări de corp între ore legate",
    "stabilitate": "Activități mutate față de varianta de pornire",
}


@dataclass(frozen=True)
class Incalcare:
    fel: str
    mesaj: str
    activitati: tuple[int, ...] = ()


@dataclass
class Evaluare:
    incalcari: list[Incalcare] = field(default_factory=list)
    termeni: dict[str, int] = field(default_factory=dict)

    @property
    def cost(self) -> int:
        return sum(self.termeni.values())

    @property
    def valida(self) -> bool:
        return not self.incalcari

    def ca_dict(self, limita: int = 300) -> dict:
        pe_fel: dict[str, int] = defaultdict(int)
        for i in self.incalcari:
            pe_fel[i.fel] += 1
        return {
            "cost": self.cost,
            "valida": self.valida,
            "termeni": [
                {"cheie": k, "eticheta": ETICHETE_TERMENI.get(k, k), "valoare": v} for k, v in self.termeni.items()
            ],
            "incalcari_pe_fel": [
                {"fel": f, "eticheta": ETICHETE_INCALCARI.get(f, f), "numar": n} for f, n in sorted(pe_fel.items())
            ],
            "incalcari": [
                {"fel": i.fel, "mesaj": i.mesaj, "activitati": list(i.activitati)} for i in self.incalcari[:limita]
            ],
        }


def _cand(d: int, h: int) -> str:
    return f"{ZILE[d]} {h}:00"


def ocupare(inst: Instanta, a: Act, p: Plasare) -> list[tuple[int, int, int]]:
    """(strat, zi, oră) ocupate de activitate."""
    return [(s, p.zi, t) for s in inst.straturi_act(a, p.paritate) for t in range(p.ora, p.ora + a.durata)]


def _ferestre(rand: list[bool]) -> int:
    ocupate = [i for i, b in enumerate(rand) if b]
    if not ocupate:
        return 0
    return ocupate[-1] - ocupate[0] + 1 - len(ocupate)


def _cel_mai_lung(rand: list[bool]) -> int:
    best = cur = 0
    for b in rand:
        cur = cur + 1 if b else 0
        best = max(best, cur)
    return best


def evalueaza(
    inst: Instanta,
    plasari: dict[int, Plasare],
    *,
    cu_sali: bool = True,
    referinta: dict[int, Plasare] | None = None,
) -> Evaluare:
    cfg = inst.config
    ev = Evaluare()
    inc = ev.incalcari
    strat_par = {s.id: s.paritate for s in inst.straturi}

    valide: dict[int, Plasare] = {}
    for a in inst.acts.values():
        p = plasari.get(a.id)
        if p is None:
            inc.append(Incalcare("neplasata", f"{a.materie} ({a.tip}) · {a.eticheta}", (a.id,)))
        elif not inst.in_grila(a, p):
            inc.append(Incalcare("grila", f"{a.materie} · {a.eticheta}: {_cand(p.zi, p.ora)}", (a.id,)))
        else:
            valide[a.id] = p

    # --- ocupări ---
    st_atom: dict[tuple, set] = defaultdict(set)  # (atom, strat, zi, oră) → itemi
    oblig: dict[tuple, set] = defaultdict(set)  # doar obligatoriile, pentru accesul la opționale
    st_prof: dict[tuple, list] = defaultdict(list)
    st_pachet: dict[tuple, list] = defaultdict(list)
    st_sala: dict[tuple, list] = defaultdict(list)
    st_cat: dict[tuple, list] = defaultdict(list)
    st_fixa: dict[tuple, list] = defaultdict(list)
    for aid, p in valide.items():
        a = inst.acts[aid]
        for s, d, t in ocupare(inst, a, p):
            for at in a.atomi:
                st_atom[(at, s, d, t)].add(("a", aid))
                oblig[(at, s, d, t)].add(aid)
            if a.pachet is not None and a.curs:
                pach = inst.pachete[a.pachet]
                item = ("k", a.pachet) if pach.alegeri == 1 else ("a", aid)
                for at in pach.tinte:
                    st_atom[(at, s, d, t)].add(item)
                if pach.alegeri > 1:
                    st_pachet[(a.pachet, s, d, t)].append(aid)
            for pr in inst.profi_strat(a, s):
                st_prof[(pr, s, d, t)].append(aid)
            if inst.foloseste_sala(a):
                st_cat[(inst.categorie_efectiva(a), s, d, t)].append(aid)
                if a.sala_fixa is not None:
                    st_fixa[(a.sala_fixa, s, d, t)].append(aid)
                if cu_sali and p.sala is not None:
                    st_sala[(p.sala, s, d, t)].append(aid)

    vazute: set[tuple] = set()

    def conflict(fel: str, cine: str, d: int, t: int, ids: list[int]) -> None:
        cheie = (fel, cine, tuple(sorted(ids)))
        if cheie in vazute:
            return
        vazute.add(cheie)
        txt = " / ".join(f"{inst.acts[i].materie} ({inst.acts[i].tip})" for i in sorted(ids))
        inc.append(Incalcare(fel, f"{cine}, {_cand(d, t)}: {txt}", tuple(sorted(ids))))

    for (at, _s, d, t), itemi in st_atom.items():
        if len(itemi) > 1:
            ids = []
            for fel, x in itemi:
                if fel == "a":
                    ids.append(x)
                else:  # jetonul unui pachet: cursurile lui din acel moment
                    ids.extend(
                        i for i, p in valide.items()
                        if inst.acts[i].pachet == x and inst.acts[i].curs and p.zi == d
                        and p.ora <= t < p.ora + inst.acts[i].durata
                    )
            conflict("studenti", inst.atomi[at].nume, d, t, sorted(set(ids)))
    for (pr, _s, d, t), ids in st_prof.items():
        if len(ids) > 1:
            conflict("profesori", inst.profesori[pr].nume if pr in inst.profesori else str(pr), d, t, ids)
    for (pk, _s, d, t), ids in st_pachet.items():
        if len(ids) > 1:
            conflict("pachet", inst.pachete[pk].nume, d, t, ids)
    for (r, _s, d, t), ids in st_sala.items():
        if len(ids) > 1:
            conflict("sali", inst.sali[r].nume if r in inst.sali else str(r), d, t, ids)
    for (r, _s, d, t), ids in st_fixa.items():
        if len(ids) > 1:
            conflict("sali", inst.sali[r].nume if r in inst.sali else str(r), d, t, ids)

    # --- disponibilitate și săli ---
    for aid, p in valide.items():
        a = inst.acts[aid]
        for pr in inst.ore_indisponibile(a, p.zi, p.ora):
            nume = inst.profesori[pr].nume if pr in inst.profesori else "?"
            inc.append(Incalcare("disponibilitate", f"{nume}: {a.materie} {_cand(p.zi, p.ora)}", (aid,)))
        if cu_sali and inst.foloseste_sala(a):
            if p.sala is None:
                inc.append(Incalcare("fara_sala", f"{a.materie} ({a.tip}) · {a.eticheta}", (aid,)))
            elif p.sala not in {s.id for s in inst.sali_eligibile(a)}:
                nume = inst.sali[p.sala].nume if p.sala in inst.sali else str(p.sala)
                inc.append(Incalcare("sala_nepotrivita", f"{a.materie} · {a.eticheta} în {nume}", (aid,)))

    if not cu_sali:
        # fără săli atribuite: condiția de numărare pe categorii (ca în etapa A a solverului)
        for (cat, _s, d, t), ids in st_cat.items():
            sali = inst.sali_categorie.get(cat, [])
            marimi = sorted({inst.acts[i].studenti for i in ids if inst.acts[i].studenti is not None})
            praguri = [(0, len(ids), len(sali))]
            for v in marimi:
                n_act = sum(1 for i in ids if (inst.acts[i].studenti or 0) >= v)
                n_sal = sum(1 for s in sali if s.capacitate is None or s.capacitate >= v)
                praguri.append((v, n_act, n_sal))
            for v, n_act, n_sal in praguri:
                if n_act > n_sal:
                    conflict("capacitate", f"{cat} (≥{v} locuri)" if v else cat, d, t, ids)
                    break

    # --- rândurile de ocupare pe plan (paritate) pentru studenți și profesori ---
    def randuri(st: dict[tuple, object]) -> dict[int, dict[str, list[list[bool]]]]:
        rez: dict[int, dict[str, list[list[bool]]]] = {}
        for (cine, s, d, t), v in st.items():
            if not v:
                continue
            r = rez.setdefault(cine, {p: [[False] * NR_ORE for _ in range(NR_ZILE)] for p in PARITATI})
            r[strat_par[s]][d][t - ORE[0]] = True
        return rez

    b_atom = randuri(st_atom)
    b_prof = randuri(st_prof)

    for at, r in b_atom.items():
        nume = inst.atomi[at].nume
        for par in PARITATI:
            for d in range(NR_ZILE):
                ore = sum(r[par][d])
                if ore > cfg.max_ore_zi:
                    inc.append(Incalcare("ore_zi", f"{nume}: {ore} ore {ZILE[d]} ({par})"))
                legate = _cel_mai_lung(r[par][d])
                if legate > cfg.max_ore_legate:
                    inc.append(Incalcare("ore_legate", f"{nume}: {legate} ore legate {ZILE[d]} ({par})"))

    # --- accesul la opționale ---
    if "acces_optionale" not in cfg.dezactivate:
        for tinte, ids, eticheta in inst.grupuri_acces:
            def accesibila(i: int, at: int) -> bool:
                if i not in valide:
                    return False
                return all(not oblig.get((at, s, d, t)) for s, d, t in ocupare(inst, inst.acts[i], valide[i]))

            for at in sorted(tinte):
                if not any(accesibila(i, at) for i in ids):
                    inc.append(Incalcare("acces_optionale", f"{inst.atomi[at].nume}: {eticheta}", tuple(ids)))

    # --- costul ---
    T = ev.termeni
    for k in ("ferestre", "zi_libera", "zile_libere_uniforme", "echilibru", "precedenta",
              "ferestre_profesori", "zile_profesori", "sala_rezerva", "preferinte"):
        T[k] = 0
    if cu_sali:
        T["continuitate"] = 0
    if referinta is not None:
        T["stabilitate"] = 0

    libere_mijloc = [0, 0, 0]  # marți, miercuri, joi
    for at, atom in inst.atomi.items():
        r = b_atom.get(at)
        if r is None:
            continue
        c = atom.coef
        T["ferestre"] += cfg.w("ferestre") * c * sum(_ferestre(r[p][d]) for p in PARITATI for d in range(NR_ZILE))
        ocupat = [any(any(r[p][d]) for p in PARITATI) for d in range(NR_ZILE)]
        orice = not all(ocupat)
        lv = not ocupat[0] or not ocupat[NR_ZILE - 1]
        T["zi_libera"] += cfg.w("zi_libera") * c * (2 * (not orice) + (not lv))
        for i, d in enumerate((1, 2, 3)):
            libere_mijloc[i] += c * (not ocupat[d])
        ore = [sum(sum(r[p][d]) for p in PARITATI) for d in range(NR_ZILE)]
        folosite = [o for o, u in zip(ore, ocupat, strict=True) if u]
        if folosite:
            T["echilibru"] += cfg.w("echilibru") * c * (max(folosite) - min(folosite))
    T["zile_libere_uniforme"] = cfg.w("zile_libere_uniforme") * (max(libere_mijloc) - min(libere_mijloc))

    for pr, r in b_prof.items():
        prof = inst.profesori.get(pr)
        T["ferestre_profesori"] += cfg.w("ferestre_profesori") * sum(
            _ferestre(r[p][d]) for p in PARITATI for d in range(NR_ZILE)
        )
        zile = sum(any(any(r[p][d]) for p in PARITATI) for d in range(NR_ZILE))
        T["zile_profesori"] += cfg.w("zile_profesori") * (prof.coef_zile if prof else 1) * zile

    def start(p: Plasare) -> int:
        return p.zi * NR_ORE + p.ora - ORE[0]

    for c, e in inst.perechi_precedenta:
        if c in valide and e in valide and start(valide[e]) < start(valide[c]):
            T["precedenta"] += cfg.w("precedenta")

    for cat, sali in inst.sali_categorie.items():
        if cat == "extern" or len(sali) < 2:
            continue
        for s in inst.straturi:
            for d in range(NR_ZILE):
                for t in ORE:
                    if len(st_cat.get((cat, s.id, d, t), ())) >= len(sali):
                        T["sala_rezerva"] += cfg.w("sala_rezerva")

    for aid, p in valide.items():
        a = inst.acts[aid]
        for t in range(p.ora, p.ora + a.durata):
            n = (t == ORE[0] or t >= 18) + inst.nepreferate(a, p.zi, t)
            T["preferinte"] += cfg.w("preferinte") * n

    if cu_sali:
        for at, atom in inst.atomi.items():
            per_zi: dict[tuple, list[tuple[int, int, int]]] = defaultdict(list)
            for aid, p in valide.items():
                a = inst.acts[aid]
                if at not in a.atomi:
                    continue
                for s in inst.straturi_act(a, p.paritate):
                    per_zi[(strat_par[s], p.zi)].append((p.ora, p.ora + a.durata, aid))
            perechi = set()
            for lista in per_zi.values():
                for h1, f1, a1 in lista:
                    for h2, _f2, a2 in lista:
                        if f1 == h2 and a1 != a2:
                            perechi.add((a1, a2))
            for a1, a2 in perechi:
                s1, s2 = valide[a1].sala, valide[a2].sala
                c1 = inst.sali[s1].corp if s1 in inst.sali else None
                c2 = inst.sali[s2].corp if s2 in inst.sali else None
                if c1 and c2 and c1 != c2:
                    T["continuitate"] += cfg.w("continuitate") * atom.coef

    if referinta is not None:
        w = cfg.w("stabilitate")
        for aid, p in valide.items():
            ref = referinta.get(aid)
            if ref is None:
                continue
            if ref.timp() != p.timp():
                T["stabilitate"] += w
            if cu_sali and ref.sala is not None and p.sala != ref.sala:
                T["stabilitate"] += max(1, w // 3)
    return ev
