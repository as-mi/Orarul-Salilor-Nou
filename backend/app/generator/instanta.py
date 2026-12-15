"""Instanța problemei de orar: date pure (fără bază de date, fără solver).

Modelare:
- **Atomi de studenți**: frunzele ierarhiei (semigrupa, sau grupa fără semigrupe). Nu modelăm
  studenți individuali; numărul de studenți al atomului intră în capacitate și în ponderi.
- **Grila**: zilele Luni–Vineri, orele 8–20, pas de o oră. O activitate de `durata` ore începe
  la ora `ora` și ține `durata` ore (ora didactică are 50 de minute, deci pauza e structurală).
- **Straturi de săptămâni**: săptămânile 1–14 grupate după tiparele activităților (impar/par,
  „sapt 1-7” ...). Două activități se pot ciocni doar într-un strat comun. Straturile dominate
  (care conțin o submulțime a activităților altui strat de aceeași paritate) sunt eliminate: orice
  conflict în ele apare și în stratul care le domină.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cached_property

from ..db.vocabular import FRECVENTE, ORA_MAX, ORA_MIN, SAPTAMANI_PE_SEMESTRU, ZILE_GENERATOR

ZILE = ZILE_GENERATOR
NR_ZILE = len(ZILE)
ORE = tuple(range(ORA_MIN, ORA_MAX))
NR_ORE = len(ORE)
PARITATI = FRECVENTE  # ("SI", "SP")
TOATE_SAPTAMANILE = frozenset(range(1, SAPTAMANI_PE_SEMESTRU + 1))

PONDERI_IMPLICITE: dict[str, int] = {
    "ferestre": 10,
    "zi_libera": 8,
    "zile_libere_uniforme": 3,
    "echilibru": 4,
    "precedenta": 5,
    "ferestre_profesori": 3,
    "zile_profesori": 3,
    "sala_rezerva": 4,
    "preferinte": 1,
    "continuitate": 4,
    "stabilitate": 6,
}

#: Familiile de constrângeri hard care pot fi relaxate (modul elastic) sau puse sub asumpții
#: (diagnosticul). Suprapunerile nu sunt niciodată relaxate.
FAMILII = {
    "disponibilitate": "disponibilitatea profesorilor",
    "ore_zi": "limita de ore pe zi",
    "ore_legate": "limita de ore legate",
    "acces_optionale": "accesul la opționale",
    "capacitate": "numărul și capacitatea sălilor",
    "blocari": "plasările blocate",
}

PENALIZARE_ELASTIC = 10_000


def paritate_saptamana(w: int) -> str:
    return "SI" if w % 2 else "SP"


def e_curs(tip: str | None) -> bool:
    return "curs" in (tip or "").lower()


@dataclass(frozen=True)
class Plasare:
    zi: int  # 0..4
    ora: int  # ora de început, 8..19
    paritate: str | None = None  # doar la activitățile bisăptămânale
    sala: int | None = None

    def timp(self) -> tuple[int, int, str | None]:
        return (self.zi, self.ora, self.paritate)


@dataclass(frozen=True)
class Act:
    id: int
    materie: str
    tip: str
    durata: int
    bisapt: bool
    masca: frozenset[int]
    #: Atomii care participă obligatoriu (gol la activitățile din pachete).
    atomi: frozenset[int]
    pachet: int | None
    curs: bool
    profesor: int | None
    categorie: str
    sala_fixa: int | None
    studenti: int | None
    eticheta: str
    id_materie: int | None = None
    #: Toți profesorii, fiecare cu săptămânile în care predă (submulțimi ale măștii), când sunt
    #: mai mulți („A / B”, „primele 7 săptămâni A, apoi B”). Gol = doar `profesor`, pe toată masca.
    echipa: tuple[tuple[int, frozenset[int]], ...] = ()

    @property
    def profi(self) -> tuple[tuple[int, frozenset[int]], ...]:
        if self.echipa:
            return self.echipa
        return ((self.profesor, self.masca),) if self.profesor is not None else ()

    @property
    def ids_profi(self) -> tuple[int, ...]:
        return tuple(dict.fromkeys(p for p, _m in self.profi))


@dataclass(frozen=True)
class SalaG:
    id: int
    nume: str
    categorie: str
    capacitate: int | None
    corp: str | None


@dataclass(frozen=True)
class Atom:
    id: int
    nume: str
    studenti: int | None

    @property
    def coef(self) -> int:
        """Ponderea atomului în termenii pentru studenți: ~1 la 10 studenți (25 dacă e necunoscut)."""
        return max(1, math.ceil((self.studenti or 25) / 10))


@dataclass(frozen=True)
class Prof:
    id: int
    nume: str
    asociat: bool = False
    indisponibil: frozenset[tuple[int, int]] = frozenset()
    preferat: frozenset[tuple[int, int]] = frozenset()

    @property
    def coef_zile(self) -> int:
        return 2 if self.asociat else 1


@dataclass(frozen=True)
class Pachet:
    id: int
    nume: str
    tinte: frozenset[int]  # atomi
    alegeri: int = 1


@dataclass(frozen=True)
class Strat:
    id: int
    paritate: str
    saptamani: frozenset[int]


@dataclass
class Config:
    max_ore_zi: int = 8
    max_ore_legate: int = 6
    #: activitățile cu durată pară încep la ore pare (8, 10, ...), ca în orarul FMI
    aliniere_pare: bool = True
    ponderi: dict[str, int] = field(default_factory=lambda: dict(PONDERI_IMPLICITE))
    #: familii relaxate: încălcarea costă PENALIZARE_ELASTIC în loc să fie interzisă
    elastic: frozenset[str] = frozenset()
    #: familii dezactivate complet (de exemplu accesul la opționale, pentru o rulare rapidă)
    dezactivate: frozenset[str] = frozenset()

    def w(self, termen: str) -> int:
        return int(self.ponderi.get(termen, PONDERI_IMPLICITE.get(termen, 0)))

    @classmethod
    def din_dict(cls, d: dict | None) -> Config:
        d = d or {}
        c = cls()
        for k in ("max_ore_zi", "max_ore_legate"):
            if d.get(k) is not None:
                setattr(c, k, int(d[k]))
        if d.get("aliniere_pare") is not None:
            c.aliniere_pare = bool(d["aliniere_pare"])
        c.ponderi.update({k: int(v) for k, v in (d.get("ponderi") or {}).items() if k in PONDERI_IMPLICITE})
        c.elastic = frozenset(f for f in d.get("elastic") or () if f in FAMILII and f not in ("blocari", "capacitate"))
        c.dezactivate = frozenset(f for f in d.get("dezactivate") or () if f == "acces_optionale")
        return c

    def ca_dict(self) -> dict:
        return {
            "max_ore_zi": self.max_ore_zi,
            "max_ore_legate": self.max_ore_legate,
            "aliniere_pare": self.aliniere_pare,
            "ponderi": dict(self.ponderi),
            "elastic": sorted(self.elastic),
            "dezactivate": sorted(self.dezactivate),
        }


@dataclass
class Instanta:
    acts: dict[int, Act]
    sali: dict[int, SalaG]
    atomi: dict[int, Atom]
    profesori: dict[int, Prof]
    pachete: dict[int, Pachet]
    config: Config = field(default_factory=Config)

    # --- straturi ---

    @cached_property
    def straturi(self) -> list[Strat]:
        # și săptămânile fiecărui profesor, ca „1-7 A, 8-14 B” să cadă în straturi diferite
        masti = sorted(
            {a.masca for a in self.acts.values()} | {m for a in self.acts.values() for _p, m in a.echipa if m},
            key=lambda m: sorted(m),
        )
        semnaturi: dict[tuple, set[int]] = {}
        for w in sorted(TOATE_SAPTAMANILE):
            sig = (paritate_saptamana(w), tuple(w in m for m in masti))
            semnaturi.setdefault(sig, set()).add(w)
        chei = list(semnaturi)

        def dominat(s: tuple, t: tuple) -> bool:
            return s != t and s[0] == t[0] and all(a <= b for a, b in zip(s[1], t[1], strict=True))

        pastrate = [s for s in chei if not any(dominat(s, t) for t in chei)]
        # o semnătură fără nicio mască nu e ocupată de nimeni
        pastrate = [s for s in pastrate if any(s[1])] or pastrate
        return [Strat(i, s[0], frozenset(semnaturi[s])) for i, s in enumerate(pastrate)]

    @cached_property
    def saptamani_strat(self) -> dict[int, frozenset[int]]:
        return {s.id: s.saptamani for s in self.straturi}

    def profi_strat(self, a: Act, s: int) -> list[int]:
        """Profesorii activității ocupați în stratul `s` (straturile nu taie săptămânile unui
        profesor, deci stratul e fie inclus, fie disjunct)."""
        w = self.saptamani_strat[s]
        return [p for p, m in a.profi if w <= m]

    @cached_property
    def straturi_paritate(self) -> dict[str, tuple[int, ...]]:
        return {p: tuple(s.id for s in self.straturi if s.paritate == p) for p in PARITATI}

    def straturi_act(self, a: Act, paritate: str | None) -> tuple[int, ...]:
        return tuple(
            s.id
            for s in self.straturi
            if s.saptamani <= a.masca and (not a.bisapt or s.paritate == paritate)
        )

    def paritati_posibile(self, a: Act) -> tuple[str | None, ...]:
        if not a.bisapt:
            return (None,)
        return tuple(p for p in PARITATI if self.straturi_act(a, p))

    # --- domenii ---

    def ore_start(self, a: Act) -> list[int]:
        ore = list(range(ORE[0], ORE[-1] + 2 - a.durata))
        if self.config.aliniere_pare and a.durata % 2 == 0:
            ore = [h for h in ore if h % 2 == 0]
        return ore

    def domeniu(self, a: Act) -> list[tuple[int, int, str | None]]:
        """Toate plasările în timp permise de grilă (fără disponibilitate)."""
        return [(d, h, p) for p in self.paritati_posibile(a) for d in range(NR_ZILE) for h in self.ore_start(a)]

    def ore_indisponibile(self, a: Act, d: int, h: int) -> dict[int, int]:
        """Profesorul → câte ore din plasare îi cad în afara disponibilității (doar cei > 0)."""
        rez = {}
        for p in a.ids_profi:
            prof = self.profesori.get(p)
            if prof is None or not prof.indisponibil:
                continue
            n = sum((d, t) in prof.indisponibil for t in range(h, h + a.durata))
            if n:
                rez[p] = n
        return rez

    def disponibil(self, a: Act, d: int, h: int) -> bool:
        return not self.ore_indisponibile(a, d, h)

    def nepreferate(self, a: Act, d: int, t: int) -> int:
        """Câți profesori ai activității n-ar prefera ora (d, t), dintre cei care au preferințe."""
        n = 0
        for p in a.ids_profi:
            prof = self.profesori.get(p)
            n += bool(prof and prof.preferat and (d, t) not in prof.preferat)
        return n

    def nume_profi(self, a: Act) -> str:
        return " / ".join(self.profesori[p].nume if p in self.profesori else "?" for p in a.ids_profi) or "?"

    def in_grila(self, a: Act, p: Plasare) -> bool:
        return 0 <= p.zi < NR_ZILE and p.ora in self.ore_start(a) and p.paritate in self.paritati_posibile(a)

    # --- relații derivate ---

    @cached_property
    def pachete_atom(self) -> dict[int, list[int]]:
        rez: dict[int, list[int]] = {}
        for p in self.pachete.values():
            for a in p.tinte:
                rez.setdefault(a, []).append(p.id)
        return rez

    @cached_property
    def sali_categorie(self) -> dict[str, list[SalaG]]:
        rez: dict[str, list[SalaG]] = {}
        for s in self.sali.values():
            rez.setdefault(s.categorie, []).append(s)
        return rez

    def sali_eligibile(self, a: Act) -> list[SalaG]:
        if a.sala_fixa is not None:
            return [self.sali[a.sala_fixa]] if a.sala_fixa in self.sali else []
        if a.categorie == "extern":
            return []
        return [
            s
            for s in self.sali_categorie.get(a.categorie, [])
            if s.capacitate is None or a.studenti is None or s.capacitate >= a.studenti
        ]

    def foloseste_sala(self, a: Act) -> bool:
        """Activitatea ocupă o sală care intră în constrângeri (nu online / extern)."""
        if a.sala_fixa is not None:
            s = self.sali.get(a.sala_fixa)
            return s is not None and s.categorie != "extern"
        return a.categorie != "extern"

    def categorie_efectiva(self, a: Act) -> str:
        if a.sala_fixa is not None and a.sala_fixa in self.sali:
            return self.sali[a.sala_fixa].categorie
        return a.categorie

    @cached_property
    def perechi_precedenta(self) -> list[tuple[int, int]]:
        """(curs, aplicație) din aceeași materie, pentru aceiași studenți: cursul întâi."""
        cursuri: dict[object, list[Act]] = {}
        for a in self.acts.values():
            if a.curs and a.id_materie is not None:
                cursuri.setdefault(a.id_materie, []).append(a)
        perechi = []
        for e in self.acts.values():
            if e.curs or e.id_materie is None:
                continue
            for c in cursuri.get(e.id_materie, []):
                if e.pachet is None and c.pachet is None:
                    ok = bool(e.atomi) and e.atomi <= c.atomi
                elif e.pachet is not None and c.pachet is not None:
                    te, tc = self.pachete[e.pachet].tinte, self.pachete[c.pachet].tinte
                    ok = bool(te) and te <= tc
                else:
                    ok = False
                if ok:
                    perechi.append((c.id, e.id))
        return perechi

    @cached_property
    def grupuri_acces(self) -> list[tuple[frozenset[int], list[int], str]]:
        """Pentru opționale: (atomii-țintă, instanțele de seminar/laborator, eticheta). Fiecare
        atom-țintă trebuie să aibă măcar o instanță fără suprapuneri cu obligatoriile lui."""
        grupuri: dict[tuple, list[int]] = {}
        for a in self.acts.values():
            if a.pachet is None or a.curs:
                continue
            tinte = self.pachete[a.pachet].tinte
            if not tinte:
                continue
            grupuri.setdefault((tinte, a.id_materie or a.materie), []).append(a.id)
        rez = []
        for (tinte, _), ids in grupuri.items():
            prim = self.acts[ids[0]]
            rez.append((tinte, sorted(ids), f"{prim.materie} ({self.pachete[prim.pachet].nume})"))
        return rez

    def atomi_ocupati(self, a: Act) -> frozenset[int]:
        """Studenții pe care o activitate îi ocupă sigur: obligatoriile, plus cursurile de pachet
        (care ocupă toți atomii-țintă)."""
        if a.pachet is not None and a.curs:
            return self.pachete[a.pachet].tinte
        return a.atomi

    def acts_profesor(self, p: int) -> list[Act]:
        return [a for a in self.acts.values() if p in a.ids_profi]
