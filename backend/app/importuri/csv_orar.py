"""Citirea și validarea CSV-ului de orar → un plan de import. Nu scrie nimic în bază.

Formatul: un rând pe activitate, așa cum apare pe pagina unei formațiuni.

    formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala
    INFO Grupa 144,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501

Obligatorii: formatiune, zi, ore, materie. Opționale: tinte (pentru pachete, separate prin „;”),
titlu (profesor), nr_locuri (sală), denumire, credite, tip_materie, forma_evaluare,
tip_disciplina, an_materie, semestru_materie, nr_ore_c, nr_ore_s, nr_ore_l, nr_ore_p (materie).

Aceeași activitate (zi, oră, profesor, materie, tip, sală, frecvență, săptămâni, semigrupă)
apărută pe mai multe pagini devine un singur rând ORA, cu un proprietar și legături ORA_GRUPA.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import time

from ..db.vocabular import FRECVENTE, ZILE
from ..domain.ierarhie import (
    Formatiune,
    normalizeaza_semigrupa,
    parse_formatiune,
    tinte_din_titlu,
)
from ..domain.saptamani import parse_interval_saptamani
from ..domain.sali import SalaNormalizata, normalizeaza_sala
from ..domain.slug import fara_diacritice

MAX_OCTETI = 5 * 1024 * 1024
MAX_RANDURI = 20_000

OBLIGATORII = ("formatiune", "zi", "ore", "materie")
COLOANE = (
    "formatiune", "zi", "ore", "profesor", "materie", "tip", "frecventa", "saptamani",
    "semigrupa", "sectiune", "sala", "tinte", "titlu", "nr_locuri", "denumire", "credite", "tip_materie",
    "forma_evaluare", "tip_disciplina", "an_materie", "semestru_materie",
    "nr_ore_c", "nr_ore_s", "nr_ore_l", "nr_ore_p",
)
#: Alte nume acceptate în antet.
ALIASURI = {
    "formatie": "formatiune", "pagina": "formatiune", "grupa": "formatiune",
    "ziua": "zi", "interval": "ore", "ora": "ore", "orele": "ore",
    "tip_ora": "tip", "sapt": "saptamani", "semigrupe": "semigrupa", "subgrupa": "semigrupa",
    "tinta": "tinte",
}
#: Lungimi maxime, ca erorile să apară pe linie, nu ca excepții din bază.
LUNGIMI = {
    "formatiune": 160, "profesor": 120, "materie": 160, "tip": 24, "saptamani": 80,
    "sala": 80, "sectiune": 16, "titlu": 40, "denumire": 200, "tip_materie": 40, "forma_evaluare": 40,
    "tip_disciplina": 40,
}
NUMERICE_MATERIE = {
    "credite": "credite", "an_materie": "an", "semestru_materie": "semestru",
    "nr_ore_c": "nr_ore_c", "nr_ore_s": "nr_ore_s", "nr_ore_l": "nr_ore_l", "nr_ore_p": "nr_ore_p",
}
TEXT_MATERIE = {"denumire": "denumire", "tip_materie": "tip_materie",
                "forma_evaluare": "forma_evaluare", "tip_disciplina": "tip_disciplina"}

_ZILE = {fara_diacritice(z).lower(): z for z in ZILE}
_RE_ORE = re.compile(
    r"^\s*(?P<h1>\d{1,2})(?:[:.](?P<m1>\d{2}))?\s*[-–]\s*(?P<h2>\d{1,2})(?:[:.](?P<m2>\d{2}))?\s*$"
)


class EroareFisier(ValueError):
    """Fișierul nu poate fi citit deloc (codare, antet, mărime)."""


@dataclass(frozen=True)
class Problema:
    linie: int | None
    coloana: str | None
    mesaj: str


@dataclass
class RandOrar:
    linie: int
    formatiune: Formatiune
    zi: str
    inceput: time
    sfarsit: time
    materie: str
    profesor: str | None
    tip: str | None
    frecventa: str | None
    saptamani: str | None
    semigrupa: str | None
    sala: SalaNormalizata | None
    tinte: tuple[str, ...] | None  # None = coloana lipsă sau goală
    #: diviziunea internă a unui opțional (`seria_1`, `sgr_11`); doar afișată
    sectiune: str | None = None
    titlu_profesor: str | None = None
    nr_locuri: int | None = None
    meta_materie: dict[str, object] = field(default_factory=dict)


#: Cheia unui nod din arbore, independentă de bază: ("grupa", "INFO", "144") etc.
CheieNod = tuple[str, ...]


@dataclass
class Nod:
    cheie: CheieNod
    tip: str  # unul din NIVELURI
    nume: str
    slug_baza: str
    parinte: CheieNod | None
    specializare: str | None = None
    an_studiu: int | None = None
    master: bool = False


@dataclass
class Activitate:
    """Un viitor rând ORA, după unificarea rândurilor identice."""

    rand: RandOrar  # primul rând; dă valorile
    proprietar: CheieNod
    legaturi: list[CheieNod]
    linii: list[int]


@dataclass
class PlanImport:
    randuri: list[RandOrar] = field(default_factory=list)
    erori: list[Problema] = field(default_factory=list)
    avertismente: list[Problema] = field(default_factory=list)
    noduri: dict[CheieNod, Nod] = field(default_factory=dict)
    activitati: list[Activitate] = field(default_factory=list)
    #: Pentru fiecare formațiune (numele din CSV): nodul ei și țintele rezolvate.
    formatiuni: dict[str, CheieNod] = field(default_factory=dict)
    tinte_pachete: dict[CheieNod, list[CheieNod]] = field(default_factory=dict)

    @property
    def valid(self) -> bool:
        return not self.erori


# ── citire ───────────────────────────────────────────────────────────────────────────────


def decodeaza(continut: bytes) -> str:
    if len(continut) > MAX_OCTETI:
        raise EroareFisier(f"fișierul depășește {MAX_OCTETI // (1024 * 1024)} MB")
    for codare in ("utf-8-sig", "cp1250"):
        try:
            return continut.decode(codare)
        except UnicodeDecodeError:
            continue
    raise EroareFisier("fișierul nu e text UTF-8")


def _cheie_coloana(nume: str) -> str:
    k = re.sub(r"[^a-z0-9]+", "_", fara_diacritice(nume).lower()).strip("_")
    return ALIASURI.get(k, k)


def citeste(text: str) -> tuple[list[tuple[int, dict[str, str]]], list[Problema]]:
    """Rândurile ca dicționare cu chei normalizate, plus problemele de antet."""
    if not text.strip():
        raise EroareFisier("fișierul e gol")
    primul = text.splitlines()[0]
    delimitator = max((",", ";", "\t"), key=primul.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimitator)
    try:
        antet = next(reader)
    except StopIteration as e:
        raise EroareFisier("fișierul e gol") from e
    chei = [_cheie_coloana(c) for c in antet]
    lipsa = [c for c in OBLIGATORII if c not in chei]
    if lipsa:
        raise EroareFisier(
            "lipsesc coloanele obligatorii: " + ", ".join(lipsa)
            + f". Antetul găsit: {', '.join(antet)}"
        )
    probleme = [
        Problema(1, c, "coloană necunoscută, ignorată") for c in chei if c and c not in COLOANE
    ]
    randuri: list[tuple[int, dict[str, str]]] = []
    for valori in reader:
        if not any(v.strip() for v in valori):
            continue
        if len(randuri) >= MAX_RANDURI:
            raise EroareFisier(f"fișierul are peste {MAX_RANDURI} de rânduri")
        rand = {k: (valori[i].strip() if i < len(valori) else "") for i, k in enumerate(chei)}
        randuri.append((reader.line_num, rand))
    return randuri, probleme


# ── validarea unui rând ──────────────────────────────────────────────────────────────────


def parse_ore(text: str) -> tuple[time, time]:
    """„10-12” → 10:00–12:00; „10:00-11:50” și „8.30-10” sunt acceptate."""
    m = _RE_ORE.match(text or "")
    if not m:
        raise ValueError(f"intervalul orar trebuie să fie de forma 10-12 sau 10:00-11:50, nu „{text}”")
    h1, h2 = int(m.group("h1")), int(m.group("h2"))
    m1, m2 = int(m.group("m1") or 0), int(m.group("m2") or 0)
    if not (0 <= h1 <= 23 and 0 <= h2 <= 24 and m1 < 60 and m2 < 60) or (h2 == 24 and m2):
        raise ValueError(f"oră invalidă în „{text}”")
    inceput = time(h1, m1)
    sfarsit = time(23, 59) if h2 == 24 else time(h2, m2)
    if inceput >= sfarsit:
        raise ValueError(f"ora de început trebuie să fie înaintea celei de sfârșit („{text}”)")
    return inceput, sfarsit


def _zi(text: str) -> str:
    z = _ZILE.get(fara_diacritice(text).strip().lower())
    if not z:
        raise ValueError(f"ziua trebuie să fie una din {', '.join(ZILE)}, nu „{text}”")
    return z


def _frecventa(text: str) -> str | None:
    t = fara_diacritice(text).strip().lower()
    if not t or t in {"-", "saptamanal", "saptamanala"}:
        return None
    if t.upper() in FRECVENTE:
        return t.upper()
    if t in {"impar", "impara", "sapt impara"}:
        return "SI"
    if t in {"par", "para", "sapt para"}:
        return "SP"
    raise ValueError(f"frecvența trebuie să fie SI, SP sau goală, nu „{text}”")


def _intreg(text: str, coloana: str) -> int | None:
    if not text:
        return None
    if not re.fullmatch(r"\d{1,5}", text):
        raise ValueError(f"{coloana} trebuie să fie un număr întreg, nu „{text}”")
    return int(text)


def _rand(linie: int, d: dict[str, str], plan: PlanImport) -> RandOrar | None:
    erori_inainte = len(plan.erori)

    def eroare(coloana: str | None, mesaj: str) -> None:
        plan.erori.append(Problema(linie, coloana, mesaj))

    for col, maxim in LUNGIMI.items():
        if len(d.get(col, "")) > maxim:
            eroare(col, f"textul are peste {maxim} de caractere")
    for col in OBLIGATORII:
        if not d.get(col):
            eroare(col, "câmp obligatoriu gol")

    zi = inceput = sfarsit = frecventa = semigrupa = None
    if d.get("zi"):
        try:
            zi = _zi(d["zi"])
        except ValueError as e:
            eroare("zi", str(e))
    if d.get("ore"):
        try:
            inceput, sfarsit = parse_ore(d["ore"])
        except ValueError as e:
            eroare("ore", str(e))
    try:
        frecventa = _frecventa(d.get("frecventa", ""))
    except ValueError as e:
        eroare("frecventa", str(e))
    sg_text = d.get("semigrupa", "")
    bucati = [b for b in re.split(r"[/,;+]", sg_text) if b.strip()]
    if len(bucati) > 1:
        # „Gr_1/Gr_2”: mai multe semigrupe împreună = toată grupa
        try:
            [normalizeaza_semigrupa(b) for b in bucati]
            plan.avertismente.append(Problema(
                linie, "semigrupa", f"„{sg_text}” cuprinde mai multe semigrupe; activitatea e trecută la toată grupa"
            ))
        except ValueError as e:
            eroare("semigrupa", str(e))
    else:
        try:
            semigrupa = normalizeaza_semigrupa(sg_text)
        except ValueError as e:
            eroare("semigrupa", str(e))
    numere: dict[str, int | None] = {}
    for col in ("nr_locuri", *NUMERICE_MATERIE):
        try:
            numere[col] = _intreg(d.get(col, ""), col)
        except ValueError as e:
            eroare(col, str(e))

    if len(plan.erori) > erori_inainte:
        return None

    saptamani = d.get("saptamani") or None
    if saptamani and parse_interval_saptamani(saptamani) is None:
        plan.avertismente.append(
            Problema(linie, "saptamani", f"„{saptamani}” nu e un interval de săptămâni academice "
                     "(ex. sapt 1-7); activitatea va apărea în toate săptămânile")
        )
    tinte_text = d.get("tinte", "")
    meta = {camp: numere[col] for col, camp in NUMERICE_MATERIE.items() if numere[col] is not None}
    meta |= {camp: d[col] for col, camp in TEXT_MATERIE.items() if d.get(col)}
    return RandOrar(
        linie=linie,
        formatiune=parse_formatiune(d["formatiune"]),
        zi=zi,  # type: ignore[arg-type]
        inceput=inceput,  # type: ignore[arg-type]
        sfarsit=sfarsit,  # type: ignore[arg-type]
        materie=" ".join(d["materie"].split()),
        profesor=" ".join(d.get("profesor", "").split()) or None,
        tip=d.get("tip") or None,
        frecventa=frecventa,
        saptamani=saptamani,
        semigrupa=semigrupa,
        sala=normalizeaza_sala(d.get("sala")),
        tinte=tuple(t.strip() for t in tinte_text.split(";") if t.strip()) or None,
        sectiune=" ".join(d.get("sectiune", "").split()) or None,
        titlu_profesor=d.get("titlu") or None,
        nr_locuri=numere.get("nr_locuri"),
        meta_materie=meta,
    )


# ── arborele de formațiuni ──────────────────────────────────────────────────────────────


def _adauga(plan: PlanImport, nod: Nod) -> CheieNod:
    plan.noduri.setdefault(nod.cheie, nod)
    return nod.cheie


def _nod_formatiune(plan: PlanImport, f: Formatiune) -> CheieNod:
    if f.e_pachet:
        return _adauga(plan, Nod(("optional", f.raw), "optional", f.raw, f.raw, None))
    spec = _adauga(
        plan, Nod(("specializare", f.specializare), "specializare", f.specializare,
                  f.specializare, None, specializare=f.specializare)
    )
    if f.fel == "master":
        nume = f"Master {f.grupa}" + (f" ({f.detaliu})" if f.detaliu else "")
        return _adauga(
            plan, Nod(("grupa", f.specializare, f.grupa), "grupa", nume[:160], f"master {f.grupa}",
                      spec, f.specializare, f.an_studiu, master=True)
        )
    serie = _adauga(
        plan, Nod(("serie", f.specializare, f.serie), "serie", f"Seria {f.serie}",
                  f"seria {f.serie}", spec, f.specializare, f.an_studiu)
    )
    return _adauga(
        plan, Nod(("grupa", f.specializare, f.grupa), "grupa", f"Grupa {f.grupa}",
                  f"grupa {f.grupa}", serie, f.specializare, f.an_studiu)
    )


def _nod_semigrupa(plan: PlanImport, grupa: CheieNod, sg: str) -> CheieNod:
    g = plan.noduri[grupa]
    return _adauga(
        plan, Nod((*grupa, sg), "semigrupa", f"{g.nume.split(' (')[0]} {sg}", f"{g.slug_baza} {sg}",
                  grupa, g.specializare, g.an_studiu)
    )


def rezolva_tinta(plan: PlanImport, text: str) -> list[CheieNod]:
    """Nodurile pe care le desemnează o țintă (vezi `domain.ierarhie`). Listă goală = necunoscută."""
    t = " ".join(text.split())
    noduri = plan.noduri.values()
    f = parse_formatiune(t)
    if not f.e_pachet:
        return [n.cheie for n in noduri if n.tip == "grupa" and n.cheie[2] == f.grupa]
    if re.fullmatch(r"\d{3}", t):
        return [n.cheie for n in noduri if n.tip == "grupa" and n.cheie[2] == t]
    if m := re.fullmatch(r"(?:seria\s+)?(\d{2})", t, re.IGNORECASE):
        return [n.cheie for n in noduri if n.tip == "serie" and n.cheie[2] == m.group(1)]
    m = re.fullmatch(r"(?P<spec>.+?)(?:\s+(?P<master>master))?(?:\s+an\s+(?P<an>\d))?", t, re.IGNORECASE)
    if not m:
        return []
    from ..domain.ierarhie import cod_specializare

    spec = cod_specializare(m.group("spec"))
    an = int(m.group("an")) if m.group("an") else None
    if an is None and not m.group("master"):
        return [n.cheie for n in noduri if n.tip == "specializare" and n.specializare == spec]
    if m.group("master"):
        return [
            n.cheie for n in noduri
            if n.tip == "grupa" and n.master and n.specializare == spec
            and (an is None or n.an_studiu == an)
        ]
    return [
        n.cheie for n in noduri
        if n.tip == "serie" and n.specializare == spec and n.an_studiu == an
    ]


# ── planul ───────────────────────────────────────────────────────────────────────────────


def _cheie_activitate(r: RandOrar) -> tuple:
    return (
        r.zi, r.inceput, r.sfarsit, r.profesor, r.materie.lower(), (r.tip or "").lower(),
        r.sala.nume if r.sala else None, r.frecventa, r.saptamani, r.semigrupa, r.sectiune,
    )


def _reduce_la_serii(plan: PlanImport, candidati: list[CheieNod]) -> list[CheieNod]:
    """Dacă o activitate apare la toate grupele unei serii, proprietarul devine seria."""
    grupe_serie: dict[CheieNod, set[CheieNod]] = {}
    for n in plan.noduri.values():
        if n.tip == "grupa" and n.parinte and plan.noduri[n.parinte].tip == "serie":
            grupe_serie.setdefault(n.parinte, set()).add(n.cheie)
    rezultat: list[CheieNod] = []
    for c in candidati:
        n = plan.noduri[c]
        serie = n.parinte if n.tip == "grupa" else None
        if serie in grupe_serie and grupe_serie[serie] <= set(candidati):
            if serie not in rezultat:
                rezultat.append(serie)
        elif c not in rezultat:
            rezultat.append(c)
    return rezultat


def construieste_plan(text: str) -> PlanImport:
    plan = PlanImport()
    randuri_brute, probleme_antet = citeste(text)
    plan.avertismente.extend(probleme_antet)
    if not randuri_brute:
        plan.erori.append(Problema(None, None, "fișierul nu are niciun rând de date"))
        return plan

    for linie, d in randuri_brute:
        if (r := _rand(linie, d, plan)) is not None:
            plan.randuri.append(r)

    # arborele: întâi formațiunile, apoi semigrupele
    nod_rand: list[CheieNod] = []
    for r in plan.randuri:
        cheie = _nod_formatiune(plan, r.formatiune)
        plan.formatiuni.setdefault(r.formatiune.raw, cheie)
        if r.semigrupa and not r.formatiune.e_pachet:
            cheie = _nod_semigrupa(plan, cheie, r.semigrupa)
        nod_rand.append(cheie)

    # țintele pachetelor: din coloana `tinte` sau deduse din titlu
    specializari = {n.specializare for n in plan.noduri.values() if n.tip == "specializare"}
    for r in plan.randuri:
        if not r.formatiune.e_pachet:
            continue
        cheie = plan.formatiuni[r.formatiune.raw]
        if cheie in plan.tinte_pachete and r.tinte is None:
            continue
        texte = r.tinte or tinte_din_titlu(r.formatiune.raw, specializari)  # type: ignore[arg-type]
        rezolvate = plan.tinte_pachete.setdefault(cheie, [])
        for t in texte:
            gasite = rezolva_tinta(plan, t)
            if not gasite:
                plan.avertismente.append(
                    Problema(r.linie, "tinte", f"ținta „{t}” nu corespunde niciunei formațiuni din fișier")
                )
            rezolvate.extend(g for g in gasite if g not in rezolvate)
    for raw, cheie in plan.formatiuni.items():
        if cheie[0] == "optional" and not plan.tinte_pachete.get(cheie):
            plan.avertismente.append(
                Problema(None, "tinte", f"pachetul „{raw}” nu are ținte: nu va apărea pe nicio "
                         "pagină de grupă (completează coloana tinte, ex. „INFO an 2”)")
            )

    # unificarea activităților identice
    grupate: dict[tuple, Activitate] = {}
    candidati: dict[tuple, list[CheieNod]] = {}
    for r, nod in zip(plan.randuri, nod_rand, strict=True):
        k = _cheie_activitate(r)
        if k not in grupate:
            grupate[k] = Activitate(r, nod, [], [])
            candidati[k] = []
        grupate[k].linii.append(r.linie)
        if nod not in candidati[k]:
            candidati[k].append(nod)
    for k, act in grupate.items():
        lista = candidati[k]
        pachete = [c for c in lista if c[0] == "optional"]
        if pachete:
            proprietar = pachete[0]
            legaturi = [c for c in lista if c != proprietar]
            for p in pachete:
                legaturi += plan.tinte_pachete.get(p, [])
        else:
            redusi = _reduce_la_serii(plan, lista)
            proprietar, legaturi = redusi[0], redusi[1:]
        act.proprietar = proprietar
        act.legaturi = list(dict.fromkeys(c for c in legaturi if c != proprietar))
        plan.activitati.append(act)
    return plan


def eticheta_nod(plan: PlanImport, cheie: CheieNod) -> str:
    """„INFO › Seria 14 › Grupa 144”."""
    parti = []
    c: CheieNod | None = cheie
    while c is not None:
        n = plan.noduri[c]
        parti.append(n.nume)
        c = n.parinte
    return " › ".join(reversed(parti))


SABLON = (
    "formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,tinte\n"
    "INFO Grupa 144,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501,\n"
    "INFO Grupa 144,Marti,18-20,Stan F,BD,Lab,,,Gr_1,L.410,\n"
    "INFO Grupa 144,Joi,8-10,Popa A,StructDate,Lab,SI,sapt 1-7,Gr_2,L.303,\n"
    "INFO Master 410 (SAL - Security and Applied Logic),Vineri,16-18,Ionescu V,CryptoApl,curs,,,,S.214,\n"
    "Optionale an II - INFO,Miercuri,14-16,Popescu M,ProgFunc,curs,SP,,,Amf.503,INFO an 2\n"
)
