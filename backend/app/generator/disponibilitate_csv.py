"""Disponibilitatea profesorilor dintr-un CSV, parțial: doar profesorii din fișier sunt înlocuiți.

Format: antet + un rând pe interval, de exemplu

    profesor;zi;de_la;pana_la;stare
    Popescu Ion;Luni;8;12;indisponibil
    Popescu Ion;Joi;10:00;14:00;preferat
    Stan F;;;;disponibil

`zi` cu sau fără diacritice; orele `8` sau `8:00`, intervalul e [de_la, pana_la) în grila 8–20;
`stare` goală = indisponibil. Un rând `disponibil` fără zi marchează profesorul ca având
disponibilitatea completată, fără restricții. Coloana opțională `email` potrivește profesorul
după contul lui."""
from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.models import Disponibilitate, DisponibilitateStare, Profesor, User
from ..db.vocabular import ORA_MAX, ORA_MIN
from ..domain.slug import fara_diacritice
from ..importuri.csv_orar import EroareFisier, Problema
from .instanta import ZILE

SABLON = (
    "profesor;zi;de_la;pana_la;stare\n"
    "Popescu Ion;Luni;8;12;indisponibil\n"
    "Popescu Ion;Joi;10;14;preferat\n"
    "Ionescu Maria;;;;disponibil\n"
)

_ALIASURI = {
    "profesor": "profesor", "nume": "profesor", "cadru_didactic": "profesor", "titular": "profesor",
    "zi": "zi", "ziua": "zi",
    "de_la": "de_la", "dela": "de_la", "inceput": "de_la", "start": "de_la", "ora_inceput": "de_la",
    "pana_la": "pana_la", "panala": "pana_la", "sfarsit": "pana_la", "final": "pana_la", "ora_sfarsit": "pana_la",
    "stare": "stare", "status": "stare", "tip": "stare",
    "email": "email", "e_mail": "email", "mail": "email",
}
_ZILE = {fara_diacritice(z).lower(): z for z in ZILE} | {fara_diacritice(z).lower()[:2]: z for z in ZILE}
_STARI = {
    "": "indisponibil", "indisponibil": "indisponibil", "i": "indisponibil", "x": "indisponibil", "nu": "indisponibil",
    "ocupat": "indisponibil",
    "preferat": "preferat", "p": "preferat", "preferinta": "preferat",
    "disponibil": "disponibil", "liber": "disponibil", "d": "disponibil",
}
_TITLURI = {
    "prof", "conf", "lect", "asist", "dr", "drd", "univ", "ing", "mat", "ms", "cs", "cercet", "phd", "dl", "dna",
}


def _cheie(nume: str) -> str:
    k = re.sub(r"[^a-z0-9]+", "_", fara_diacritice(nume).lower()).strip("_")
    return _ALIASURI.get(k, k)


def tokeni(nume: str) -> list[str]:
    """„Conf. dr. Popescu-Ionescu I.” → [popescu, ionescu, i]"""
    t = re.split(r"[^a-z]+", fara_diacritice(nume).lower())
    return [x for x in t if x and x not in _TITLURI]


def _acopera(scurt: list[str], lung: list[str]) -> bool:
    """Fiecare token din `scurt` e un token din `lung` sau inițiala unuia; măcar unul întreg."""
    ramase = list(lung)
    intregi = 0
    for t in sorted(scurt, key=len, reverse=True):
        if t in ramase:
            ramase.remove(t)
            intregi += 1
            continue
        if len(t) <= 2:
            gasit = next((r for r in ramase if r.startswith(t)), None)
            if gasit is not None:
                ramase.remove(gasit)
                continue
        return False
    return intregi > 0


def potriveste(nume: str, profesori: list[tuple[int, str]]) -> list[int]:
    """Profesorii care se potrivesc unui nume: întâi aceiași tokeni (în orice ordine), apoi
    nume cu inițiale („Stan F” ↔ „Florin Stan”)."""
    t = tokeni(nume)
    if not t:
        return []
    exacte = [i for i, n in profesori if sorted(tokeni(n)) == sorted(t)]
    if exacte:
        return exacte
    return [i for i, n in profesori if (tp := tokeni(n)) and (_acopera(tp, t) or _acopera(t, tp))]


def _ora(text: str, sfarsit: bool) -> int:
    m = re.fullmatch(r"(\d{1,2})(?:[:.h](\d{2}))?", text.strip())
    if not m:
        raise ValueError(f"oră necunoscută: „{text}”")
    h, minute = int(m.group(1)), int(m.group(2) or 0)
    if minute >= 60:
        raise ValueError(f"oră necunoscută: „{text}”")
    # intervalul se extinde la ore întregi (8:30–10:30 → 8–11)
    return h + math.ceil(minute / 60) if sfarsit else h


@dataclass
class RandDisp:
    linie: int
    profesor: str
    email: str | None
    zi: str | None
    de_la: int | None
    pana_la: int | None
    stare: str


@dataclass
class FisierDisp:
    randuri: list[RandDisp] = field(default_factory=list)
    probleme: list[Problema] = field(default_factory=list)


def parseaza(text: str) -> FisierDisp:
    if not text.strip():
        raise EroareFisier("fișierul e gol")
    primul = text.splitlines()[0]
    delim = max((";", ",", "\t"), key=primul.count)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    antet = [_cheie(c) for c in next(reader)]
    if "profesor" not in antet and "email" not in antet:
        raise EroareFisier("antetul trebuie să aibă coloana „profesor” (sau „email”)")
    lipsa = [c for c in ("zi", "de_la", "pana_la") if c not in antet]
    if lipsa:
        raise EroareFisier(f"lipsesc coloanele: {', '.join(lipsa)}")
    rez = FisierDisp()
    for nr, rand in enumerate(reader, start=2):
        if not any(c.strip() for c in rand):
            continue
        d = {antet[i]: (rand[i] if i < len(rand) else "").strip() for i in range(len(antet))}

        def eroare(col: str | None, mesaj: str) -> None:
            rez.probleme.append(Problema(nr, col, mesaj))

        prof, email = d.get("profesor", ""), d.get("email") or None
        if not prof and not email:
            eroare("profesor", "lipsește profesorul")
            continue
        st = _STARI.get(fara_diacritice(d.get("stare", "")).lower())
        if st is None:
            eroare("stare", f"stare necunoscută: „{d.get('stare')}” (indisponibil, preferat, disponibil)")
            continue
        if st == "disponibil" and not d["zi"]:
            rez.randuri.append(RandDisp(nr, prof, email, None, None, None, st))
            continue
        zi = _ZILE.get(fara_diacritice(d["zi"]).lower())
        if zi is None:
            eroare("zi", f"zi necunoscută: „{d['zi']}” (Luni–Vineri)")
            continue
        try:
            de_la = _ora(d["de_la"], False) if d["de_la"] else ORA_MIN
            pana_la = _ora(d["pana_la"], True) if d["pana_la"] else ORA_MAX
        except ValueError as e:
            eroare("de_la", str(e))
            continue
        de_la, pana_la = max(de_la, ORA_MIN), min(pana_la, ORA_MAX)
        if de_la >= pana_la:
            eroare("pana_la", f"interval gol în grila {ORA_MIN}–{ORA_MAX}: {d['de_la']}–{d['pana_la']}")
            continue
        rez.randuri.append(RandDisp(nr, prof, email, zi, de_la, pana_la, st))
    return rez


# ---------------------------------------------------------------- aplicarea pe bază


@dataclass
class PlanDisp:
    fisier: FisierDisp
    #: profesor → (zi, oră) → stare
    ore: dict[int, dict[tuple[str, int], str]]
    nume_csv: dict[int, str]
    necunoscuti: dict[str, list[int]]
    ambigui: dict[str, list[str]]
    actiuni: dict[int, str]  # nou | inlocuieste | sarit


def planifica(db: Session, id_perioada: int, text: str, suprascrie: bool) -> PlanDisp:
    f = parseaza(text)
    profi = [(p.id_profesor, p.nume) for p in db.scalars(select(Profesor))]
    nume_prof = dict(profi)
    dupa_email = {
        (u.email or "").lower(): p.id_profesor
        for p, u in db.execute(select(Profesor, User).join(User, User.id == Profesor.id_user))
        if u.email
    }
    ore: dict[int, dict[tuple[str, int], str]] = {}
    nume_csv: dict[int, str] = {}
    necunoscuti: dict[str, list[int]] = {}
    ambigui: dict[str, list[str]] = {}
    cache: dict[str, list[int]] = {}
    for r in f.randuri:
        ids = [dupa_email[r.email.lower()]] if r.email and r.email.lower() in dupa_email else None
        if ids is None:
            if r.profesor not in cache:
                cache[r.profesor] = potriveste(r.profesor, profi)
            ids = cache[r.profesor]
        if not ids:
            necunoscuti.setdefault(r.profesor or r.email or "?", []).append(r.linie)
            continue
        if len(ids) > 1:
            ambigui[r.profesor] = sorted(nume_prof[i] for i in ids)
            continue
        pid = ids[0]
        nume_csv.setdefault(pid, r.profesor or r.email or "")
        celule = ore.setdefault(pid, {})
        if r.zi is None:
            continue
        for h in range(r.de_la, r.pana_la):
            # indisponibil bate preferat când intervalele se suprapun
            if celule.get((r.zi, h)) != "indisponibil":
                celule[(r.zi, h)] = r.stare
    stari = {
        s.id_profesor: s.sursa
        for s in db.scalars(select(DisponibilitateStare).where(DisponibilitateStare.id_perioada == id_perioada))
    }
    cu_ore = set(db.scalars(select(Disponibilitate.id_profesor).where(Disponibilitate.id_perioada == id_perioada)))
    actiuni: dict[int, str] = {}
    for pid in ore:
        sursa = stari.get(pid) or ("admin" if pid in cu_ore else None)
        if sursa is None:
            actiuni[pid] = "nou"
        elif sursa in ("admin", "profesor") and not suprascrie:
            actiuni[pid] = "sarit"
        else:
            actiuni[pid] = "inlocuieste"
    return PlanDisp(f, ore, nume_csv, necunoscuti, ambigui, actiuni)


def rezumat(db: Session, plan: PlanDisp) -> dict:
    nume = {p.id_profesor: p.nume for p in db.scalars(select(Profesor).where(Profesor.id_profesor.in_(list(plan.ore) or [-1])))}
    return {
        "valid": not plan.fisier.probleme,
        "randuri": len(plan.fisier.randuri),
        "probleme": [{"linie": p.linie, "coloana": p.coloana, "mesaj": p.mesaj} for p in plan.fisier.probleme[:200]],
        "profesori": sorted(
            (
                {
                    "id": pid, "nume": nume.get(pid, "?"), "nume_csv": plan.nume_csv.get(pid, ""),
                    "indisponibil": sum(1 for s in o.values() if s == "indisponibil"),
                    "preferat": sum(1 for s in o.values() if s == "preferat"),
                    "actiune": plan.actiuni[pid],
                }
                for pid, o in plan.ore.items()
            ),
            key=lambda x: x["nume"],
        ),
        "necunoscuti": [{"nume": n, "linii": l[:10]} for n, l in sorted(plan.necunoscuti.items())],
        "ambigui": [{"nume": n, "candidati": c} for n, c in sorted(plan.ambigui.items())],
    }


def marcheaza(db: Session, id_profesor: int, id_perioada: int, sursa: str) -> None:
    s = db.get(DisponibilitateStare, (id_profesor, id_perioada)) or DisponibilitateStare(
        id_profesor=id_profesor, id_perioada=id_perioada
    )
    s.sursa, s.completata_la = sursa, datetime.now().replace(microsecond=0)
    db.add(s)


def aplica(db: Session, id_perioada: int, plan: PlanDisp) -> dict:
    if plan.fisier.probleme:
        raise ValueError(f"fișierul are {len(plan.fisier.probleme)} probleme; corectează-le întâi")
    scrisi = 0
    for pid, celule in plan.ore.items():
        if plan.actiuni[pid] == "sarit":
            continue
        db.execute(
            delete(Disponibilitate).where(Disponibilitate.id_perioada == id_perioada, Disponibilitate.id_profesor == pid)
        )
        db.add_all(
            Disponibilitate(id_profesor=pid, id_perioada=id_perioada, zi=zi, ora=h, stare=st)
            for (zi, h), st in sorted(celule.items())
            if st != "disponibil"
        )
        marcheaza(db, pid, id_perioada, "csv")
        scrisi += 1
    db.flush()
    return {"profesori": scrisi, "sariti": sum(1 for a in plan.actiuni.values() if a == "sarit")}
