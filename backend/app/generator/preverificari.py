"""Primul nivel de diagnostic: verificări statice, înainte de solver, cu mesaje în clar.

Erorile fac problema sigur imposibilă (solverul nici nu pornește); avertismentele spun ce date
lipsesc sau sunt aproximate."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .instanta import NR_ORE, NR_ZILE, PARITATI, Act, Instanta, Plasare
from .verificare import evalueaza


@dataclass(frozen=True)
class Constatare:
    nivel: str  # eroare | avertisment | info
    fel: str
    mesaj: str

    def ca_dict(self) -> dict:
        return {"nivel": self.nivel, "fel": self.fel, "mesaj": self.mesaj}


def _incarcare(inst: Instanta, acts: list[Act]) -> dict[str, int]:
    """Orele minime pe fiecare paritate: săptămânalele în ambele, bisăptămânalele împărțite."""
    rez = {}
    for par in PARITATI:
        fixe = sum(a.durata for a in acts if not a.bisapt and any(inst.straturi[s].paritate == par for s in inst.straturi_act(a, None)))
        bi = sum(a.durata for a in acts if a.bisapt)
        rez[par] = fixe + math.ceil(bi / 2)
    return rez


def preverifica(inst: Instanta, blocari: dict[int, Plasare] | None = None) -> list[Constatare]:
    cfg = inst.config
    rez: list[Constatare] = []
    blocari = blocari or {}
    elastic_disp = "disponibilitate" in cfg.elastic

    def eroare(fel: str, mesaj: str) -> None:
        rez.append(Constatare("eroare", fel, mesaj))

    def avert(fel: str, mesaj: str) -> None:
        rez.append(Constatare("avertisment", fel, mesaj))

    if not inst.acts:
        eroare("cerinte", "nu există cerințe pentru această perioadă: preia-le din orarul actual")
        return rez

    # activități fără nicio plasare posibilă
    for a in inst.acts.values():
        if a.durata > NR_ORE:
            eroare("durata", f"{a.materie} · {a.eticheta}: durata de {a.durata} ore nu încape într-o zi")
            continue
        dom = inst.domeniu(a)
        if not dom:
            eroare("grila", f"{a.materie} · {a.eticheta}: niciun interval al grilei nu se potrivește tiparului")
            continue
        if not elastic_disp and not any(inst.disponibil(a, d, h) for d, h, _p in dom):
            eroare(
                "disponibilitate",
                f"{a.materie} ({a.tip}) · {a.eticheta}: {inst.nume_profi(a)} nu au niciun interval comun "
                f"liber de {a.durata} ore",
            )
        if inst.foloseste_sala(a) and not inst.sali_eligibile(a):
            cap = f", {a.studenti} studenți" if a.studenti else ""
            eroare("sali", f"{a.materie} · {a.eticheta}: nicio sală de tip {inst.categorie_efectiva(a)}{cap}")

    # profesori: ore de ținut vs. ore disponibile
    pe_prof: dict[int, list[Act]] = defaultdict(list)
    for a in inst.acts.values():
        for pr in a.ids_profi:
            pe_prof[pr].append(a)
    for pid, acts in pe_prof.items():
        prof = inst.profesori.get(pid)
        if prof is None:
            continue
        libere = NR_ZILE * NR_ORE - len(prof.indisponibil)
        for par, ore in _incarcare(inst, acts).items():
            if ore > libere and not elastic_disp:
                eroare("disponibilitate", f"{prof.nume}: {ore} ore de ținut ({par}), dar doar {libere} ore disponibile")
                break

    # atomi: ore obligatorii vs. limita săptămânală
    pe_atom: dict[int, list[Act]] = defaultdict(list)
    for a in inst.acts.values():
        for at in a.atomi:
            pe_atom[at].append(a)
    if "ore_zi" not in cfg.elastic:
        for at, acts in pe_atom.items():
            for par, ore in _incarcare(inst, acts).items():
                if ore > NR_ZILE * cfg.max_ore_zi:
                    eroare(
                        "ore_zi",
                        f"{inst.atomi[at].nume}: {ore} ore obligatorii ({par}) depășesc {NR_ZILE} × {cfg.max_ore_zi} ore pe zi",
                    )
                    break

    # categorii de săli: cerere vs. ofertă
    pe_cat: dict[str, list[Act]] = defaultdict(list)
    for a in inst.acts.values():
        if inst.foloseste_sala(a):
            pe_cat[inst.categorie_efectiva(a)].append(a)
    for cat, acts in pe_cat.items():
        n = len(inst.sali_categorie.get(cat, []))
        if n == 0:
            eroare("sali", f"{len(acts)} activități cer săli de tip {cat}, dar nu există niciuna")
            continue
        for par, ore in _incarcare(inst, acts).items():
            if ore > n * NR_ZILE * NR_ORE:
                eroare("sali", f"săli de tip {cat}: {ore} ore cerute ({par}), {n} săli × {NR_ZILE * NR_ORE} ore")
                break

    # blocările: între ele nu au voie să se ciocnească
    if blocari:
        sub = type(inst)(
            {i: inst.acts[i] for i in blocari if i in inst.acts},
            inst.sali, inst.atomi, inst.profesori, inst.pachete, cfg,
        )
        ev = evalueaza(sub, {i: p for i, p in blocari.items() if i in inst.acts}, cu_sali=False)
        for i in ev.incalcari:
            if i.fel in ("studenti", "profesori", "sali", "pachet", "grila", "disponibilitate"):
                eroare("blocari", f"plasări blocate incompatibile: {i.mesaj}")

    # date lipsă
    fara_cap = [s.nume for s in inst.sali.values() if s.capacitate is None and s.categorie != "extern"]
    if fara_cap:
        avert("date", f"{len(fara_cap)} săli fără capacitate: capacitatea nu e verificată pentru ele")
    fara_stud = [a for a in inst.atomi.values() if not a.studenti]
    if fara_stud:
        avert("date", f"{len(fara_stud)} grupe/semigrupe fără număr de studenți (se presupun 25 la ponderi)")
    fara_tinte = [p.nume for p in inst.pachete.values() if not p.tinte]
    for nume in fara_tinte:
        avert("pachete", f"pachetul „{nume}” nu are formațiuni-țintă: nu se verifică accesul studenților")
    fara_prof = sum(1 for a in inst.acts.values() if a.profesor is None)
    if fara_prof:
        avert("profesori", f"{fara_prof} activități fără profesor")
    fara_disp = [p for p in inst.profesori.values() if not p.indisponibil and not p.preferat]
    if fara_disp:
        rez.append(
            Constatare("info", "disponibilitate", f"{len(fara_disp)} din {len(inst.profesori)} profesori nu și-au marcat disponibilitatea (se consideră disponibili oricând)")
        )
    return rez
