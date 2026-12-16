"""Aplicarea unei citiri, partea care nu trece prin CSV: tutoriatele și locurile sălilor.

- Tutoriatele (rândurile cu FEL = tutoriat) înlocuiesc tutoriatele semestrului venite dintr-o
  citire anterioară (ID_CITIRE nu e NULL); cele făcute altfel rămân neatinse. Idempotent.
- Tabelul oficial al sălilor (CITIRE_WEB.SALI_TABEL) completează SALA.NR_LOCURI și aduce în
  bază sălile din tabel care nu au nicio oră: sunt săli libere tot semestrul, nu inexistente.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..citire_web.tutoriate import parse_titlu_tutoriat
from ..db.models import CitireRand, CitireWeb, Sala, Tutoriat
from ..domain.sali import normalizeaza_sala
from ..domain.slug import slug_unic
from .csv_orar import _zi, parse_ore


@dataclass
class PlanTutoriate:
    tutoriate: list[dict] = field(default_factory=list)
    avertismente: list[str] = field(default_factory=list)


def planifica_tutoriate(randuri: list[CitireRand]) -> PlanTutoriate:
    """Ce ar intra în TUTORIAT, fără să scrie nimic (pentru previzualizare și aplicare)."""
    plan = PlanTutoriate()
    titluri_rele: set[str] = set()
    for r in randuri:
        if r.fel != "tutoriat" or r.omis:
            continue
        titlu = parse_titlu_tutoriat(r.formatiune)
        if titlu is None:
            titluri_rele.add(r.formatiune)
            continue
        if not r.materie.strip():
            plan.avertismente.append(f"{r.formatiune} / {r.zi} {r.ore}: fără materie, sărit")
            continue
        try:
            zi = _zi(r.zi)
            inceput, sfarsit = parse_ore(r.ore)
        except ValueError as e:
            plan.avertismente.append(f"{r.formatiune} / {r.zi} {r.ore}: {e}")
            continue
        plan.tutoriate.append({
            "materie": " ".join(r.materie.split())[:160],
            "zi": zi,
            "inceput": inceput,
            "sfarsit": sfarsit,
            "sala": normalizeaza_sala(r.sala),
            "specializare": titlu.specializare,
            "serii": titlu.text,
        })
    plan.avertismente[:0] = [
        f"pagina de tutoriate „{t}” nu spune specializarea și seria (ex. „Tutoriat (INFO seriile 13, 14)”); "
        "rândurile ei nu se aplică — corectează formațiunea în coadă"
        for t in sorted(titluri_rele)
    ]
    return plan


def _sala(db: Session, cache: dict[str, Sala], norm) -> Sala | None:  # noqa: ANN001  # SalaNormalizata | None
    if norm is None:
        return None
    if norm.nume in cache:
        return cache[norm.nume]
    s = db.scalar(select(Sala).where(Sala.nume == norm.nume))
    if s is None:
        s = Sala(nume=norm.nume, slug=slug_unic(norm.nume, _slug_ocupat(db), 90), tip=norm.tip, blocata=False)
        db.add(s)
        db.flush()
    cache[norm.nume] = s
    return s


def _slug_ocupat(db: Session):  # noqa: ANN202
    return lambda slug: db.scalar(select(Sala.id_sala).where(Sala.slug == slug)) is not None


def aplica_tutoriate(db: Session, c: CitireWeb, plan: PlanTutoriate) -> int:
    """Înlocuiește tutoriatele semestrului venite din citiri cu cele din plan. Fără commit."""
    db.execute(
        delete(Tutoriat).where(
            Tutoriat.an_univ == c.an_univ, Tutoriat.semestru == c.semestru, Tutoriat.id_citire.is_not(None)
        )
    )
    cache: dict[str, Sala] = {}
    acum = datetime.now().replace(microsecond=0)
    for t in plan.tutoriate:
        sala = _sala(db, cache, t["sala"])
        db.add(Tutoriat(
            an_univ=c.an_univ, semestru=c.semestru, materie=t["materie"], zi_saptamana=t["zi"],
            ora_inceput=t["inceput"], ora_sfarsit=t["sfarsit"], id_sala=sala.id_sala if sala else None,
            specializare=t["specializare"], serii=t["serii"], id_citire=c.id_citire, creat_la=acum,
        ))
    return len(plan.tutoriate)


def sali_din_tabel(c: CitireWeb) -> list[tuple[str, int | None]]:
    try:
        return [(str(n), int(loc) if loc is not None else None) for n, loc in json.loads(c.sali_tabel or "[]")]
    except (ValueError, TypeError):
        return []


def completeaza_locuri(db: Session, sali: list[tuple[str, int | None]]) -> dict:
    """Scrie SALA.NR_LOCURI din tabelul oficial și adaugă sălile din tabel care lipsesc. Fără commit."""
    cache: dict[str, Sala] = {}
    completate, adaugate = 0, []
    for nume, locuri in sali:
        norm = normalizeaza_sala(nume)
        if norm is None or len(norm.nume) > 80:
            continue
        exista = db.scalar(select(Sala.id_sala).where(Sala.nume == norm.nume)) is not None
        s = _sala(db, cache, norm)
        if not exista:
            adaugate.append(norm.nume)
        # doar unde lipsesc: un număr pus de admin (sau din CSV) nu e suprascris de OCR
        if s is not None and locuri is not None and s.nr_locuri is None:
            s.nr_locuri = locuri
            completate += 1
    return {"completate": completate, "adaugate": adaugate}
