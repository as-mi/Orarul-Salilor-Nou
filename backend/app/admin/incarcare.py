"""Acțiunea „Încărcare orar”: CSV → previzualizare → aplicare; perioadele și istoricul."""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva, perioade_cu_ore
from ..domain.coprofesori import separa_nume
from ..db.models import Materie, Perioada, Profesor, Sala, SursaOrar, VersiuneOrar
from ..domain.an_universitar import valideaza_an
from ..domain.slug import slugify
from ..importuri.aplica import ImportRefuzat, aplica, numar_ore, perioada
from .deps import utilizator_conectat
from ..importuri.csv_orar import (
    SABLON,
    EroareFisier,
    PlanImport,
    Problema,
    construieste_plan,
    decodeaza,
    eticheta_nod,
)

router = APIRouter(tags=["admin: încărcare"])
LIMITA_PROBLEME = 300


async def _citeste(an: str, semestru: int, fisier: UploadFile) -> tuple[PlanImport, str, str, str]:
    try:
        valideaza_an(an)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if semestru not in (1, 2):
        raise HTTPException(422, "semestrul trebuie să fie 1 sau 2")
    continut = await fisier.read()
    try:
        text = decodeaza(continut)
        plan = construieste_plan(text)
    except EroareFisier as e:
        raise HTTPException(422, str(e)) from e
    return plan, fisier.filename or "orar.csv", hashlib.sha256(continut).hexdigest(), text


def _probleme(lista: list[Problema]) -> list[dict]:
    return [
        {"linie": p.linie, "coloana": p.coloana, "mesaj": p.mesaj} for p in lista[:LIMITA_PROBLEME]
    ]


def previzualizare_plan(db: Session, plan: PlanImport, an: str, semestru: int, fisier: str) -> dict:
    """Ce ar face importul planului: numărători, probleme, formațiuni, ce e nou. Fără scrieri."""
    arbore: dict[str, int] = {}
    for n in plan.noduri.values():
        arbore[n.tip] = arbore.get(n.tip, 0) + 1
    randuri_pe_formatiune: dict[str, int] = {}
    for r in plan.randuri:
        randuri_pe_formatiune[r.formatiune.raw] = randuri_pe_formatiune.get(r.formatiune.raw, 0) + 1
    formatiuni = [
        {
            "nume": raw,
            "nivel": plan.noduri[cheie].tip,
            "cale": eticheta_nod(plan, cheie),
            "randuri": randuri_pe_formatiune.get(raw, 0),
            "tinte": [eticheta_nod(plan, t) for t in plan.tinte_pachete.get(cheie, [])],
        }
        for raw, cheie in sorted(plan.formatiuni.items(), key=lambda kv: (kv[1][0] == "optional", kv[0]))
    ]
    profesori = {n for r in plan.randuri for n, _s in separa_nume(r.profesor)}
    sali = {r.sala.nume: r.sala.tip for r in plan.randuri if r.sala}
    materii = {slugify(r.materie)[:180]: r.materie for r in plan.randuri}
    exist_prof = set(db.scalars(select(Profesor.nume).where(Profesor.nume.in_(profesori))))
    exist_sali = set(db.scalars(select(Sala.nume).where(Sala.nume.in_(list(sali)))))
    exist_mat = set(db.scalars(select(Materie.slug).where(Materie.slug.in_(list(materii)))))
    p = perioada(db, an, semestru, creeaza=False)
    return {
        "an": an,
        "semestru": semestru,
        "fisier": fisier,
        "valid": plan.valid,
        "randuri": len(plan.randuri),
        "activitati": len(plan.activitati),
        "legaturi": sum(len(a.legaturi) for a in plan.activitati),
        "erori": _probleme(plan.erori),
        "total_erori": len(plan.erori),
        "avertismente": _probleme(plan.avertismente),
        "total_avertismente": len(plan.avertismente),
        "arbore": arbore,
        "formatiuni": formatiuni,
        "noi": {
            "profesori": sorted(profesori - exist_prof),
            "sali": [{"nume": n, "tip": t} for n, t in sorted(sali.items()) if n not in exist_sali],
            "materii": sorted(v for k, v in materii.items() if k not in exist_mat),
        },
        "inlocuieste": {"ore_existente": numar_ore(db, p.id_perioada) if p else 0},
    }


@router.get("/incarcare/sablon")
def sablon() -> Response:
    return Response(
        SABLON,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="orar-sablon.csv"'},
    )


@router.post("/incarcare/previzualizare")
async def previzualizare(
    an: Annotated[str, Form()],
    semestru: Annotated[int, Form()],
    fisier: Annotated[UploadFile, File()],
    db: Session = Depends(get_db),
) -> dict:
    plan, nume, _, _ = await _citeste(an, semestru, fisier)
    return previzualizare_plan(db, plan, an, semestru, nume)


@router.post("/incarcare/aplica")
async def aplica_import(
    an: Annotated[str, Form()],
    semestru: Annotated[int, Form()],
    fisier: Annotated[UploadFile, File()],
    admin: Annotated[dict[str, Any], Depends(utilizator_conectat)],
    db: Session = Depends(get_db),
) -> dict:
    plan, nume, amprenta, text = await _citeste(an, semestru, fisier)
    return aplica_plan(db, plan, an, semestru, nume, amprenta, text, fel="csv", autor=admin.get("nume"))


def aplica_plan(
    db: Session, plan: PlanImport, an: str, semestru: int, nume: str, amprenta: str, continut: str,
    *, fel: str = "csv", autor: str | None = None, restaurata_din: int | None = None,
) -> dict:
    """Aplică planul, îl păstrează ca versiune nouă a semestrului și face commit; la orice eșec,
    rollback (422 pentru un import refuzat)."""
    try:
        rezultat = aplica(db, plan, an, semestru, nume, amprenta, fel=fel)
        ultima = db.scalar(select(func.max(VersiuneOrar.numar)).where(VersiuneOrar.id_perioada == rezultat.id_perioada))
        db.add(VersiuneOrar(
            id_perioada=rezultat.id_perioada, numar=(ultima or 0) + 1, fel=fel, sursa=nume[:255], amprenta=amprenta,
            continut=continut, nr_ore=rezultat.ore_inserate, restaurata_din=restaurata_din,
            creata_de=(autor or None) and autor[:120], creata_la=datetime.now().replace(microsecond=0),
        ))
        db.commit()
    except ImportRefuzat as e:
        db.rollback()
        raise HTTPException(422, str(e)) from e
    except Exception:
        db.rollback()
        raise
    return {"rezultat": rezultat.__dict__, "avertismente": len(plan.avertismente)}


@router.get("/incarcare/istoric")
def istoric(db: Session = Depends(get_db)) -> list[dict]:
    return [
        {
            "an": s.an_univ,
            "semestru": s.semestru,
            "fel": s.fel,
            "sursa": s.url,
            "ingestat_la": s.ingestat_la.isoformat() if s.ingestat_la else None,
        }
        for s in db.scalars(
            select(SursaOrar).order_by(SursaOrar.ingestat_la.desc().nulls_last())
        )
    ]


@router.get("/perioade")
def perioade(db: Session = Depends(get_db)) -> dict:
    efectiva = perioada_efectiva(db)
    return {
        "perioade": [
            {
                "id": p.id_perioada,
                "an": p.an_univ,
                "semestru": p.semestru,
                "implicita": p.implicita,
                "ore": n,
            }
            for p, n in perioade_cu_ore(db)
        ],
        "efectiva": efectiva.id_perioada if efectiva else None,
    }


def _versiune(db: Session, vid: int) -> VersiuneOrar:
    v = db.get(VersiuneOrar, vid)
    if v is None:
        raise HTTPException(404, "versiunea nu există")
    return v


@router.get("/perioade/{id_perioada}/versiuni")
def versiuni(id_perioada: int, db: Session = Depends(get_db)) -> dict:
    """Toate importurile aplicate semestrului, de la cel mai nou; primul e cel în vigoare."""
    p = db.get(Perioada, id_perioada)
    if p is None:
        raise HTTPException(404, "perioada nu există")
    lista = list(db.scalars(
        select(VersiuneOrar).where(VersiuneOrar.id_perioada == id_perioada).order_by(VersiuneOrar.numar.desc())
    ))
    return {
        "an": p.an_univ, "semestru": p.semestru, "ore_acum": numar_ore(db, id_perioada),
        "versiuni": [
            {
                "id": v.id, "numar": v.numar, "fel": v.fel, "sursa": v.sursa, "amprenta": v.amprenta[:16],
                "nr_ore": v.nr_ore, "restaurata_din": v.restaurata_din, "creata_de": v.creata_de,
                "creata_la": v.creata_la.isoformat(), "in_vigoare": i == 0,
            }
            for i, v in enumerate(lista)
        ],
    }


@router.get("/versiuni/{vid}/fisier")
def descarca_versiune(vid: int, db: Session = Depends(get_db)) -> Response:
    v = _versiune(db, vid)
    p = db.get(Perioada, v.id_perioada)
    nume = f"orar-{p.an_univ}-sem{p.semestru}-v{v.numar}.csv" if p else f"orar-v{v.numar}.csv"
    return Response(
        v.continut, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{nume}"'}
    )


def _activitati(text: str) -> Counter[tuple[str, ...]]:
    """Activitățile unui CSV, ca rânduri comparabile: formațiune, zi, ore, materie, tip,
    profesor, sală, frecvență, semigrupă."""
    plan = construieste_plan(text)
    rez: Counter[tuple[str, ...]] = Counter()
    for a in plan.activitati:
        r = a.rand
        rez[(
            eticheta_nod(plan, a.proprietar), r.zi, f"{r.inceput:%H:%M}–{r.sfarsit:%H:%M}", r.materie, r.tip or "",
            r.profesor or "", r.sala.nume if r.sala else "", r.frecventa or "", r.semigrupa or "",
        )] += 1
    return rez


CAMPURI_DIF = ("formatiune", "zi", "ore", "materie", "tip", "profesor", "sala", "frecventa", "semigrupa")


@router.get("/versiuni/{vid}/diferente")
def diferente(vid: int, fata_de: int | None = None, db: Session = Depends(get_db)) -> dict:
    """Ce are versiunea în plus și în minus față de alta (implicit, față de cea în vigoare)."""
    v = _versiune(db, vid)
    if fata_de is None:
        alta = db.scalar(
            select(VersiuneOrar).where(VersiuneOrar.id_perioada == v.id_perioada).order_by(VersiuneOrar.numar.desc()).limit(1)
        )
    else:
        alta = _versiune(db, fata_de)
    assert alta is not None
    a, b = _activitati(v.continut), _activitati(alta.continut)

    def lista(c: Counter[tuple[str, ...]]) -> list[dict[str, str]]:
        return [dict(zip(CAMPURI_DIF, k)) for k in sorted(c.elements())][:LIMITA_PROBLEME]

    plus, minus = a - b, b - a
    return {
        "versiune": v.numar, "fata_de": alta.numar,
        "in_plus": lista(plus), "in_minus": lista(minus),
        "total_plus": sum(plus.values()), "total_minus": sum(minus.values()),
    }


@router.post("/versiuni/{vid}/restaureaza")
def restaureaza(vid: int, admin: Annotated[dict[str, Any], Depends(utilizator_conectat)], db: Session = Depends(get_db)) -> dict:
    """Reaplică o versiune veche: devine o versiune nouă (cea în vigoare), cu același conținut."""
    v = _versiune(db, vid)
    p = db.get(Perioada, v.id_perioada)
    assert p is not None
    plan = construieste_plan(v.continut)
    return aplica_plan(
        db, plan, p.an_univ, p.semestru, v.sursa, v.amprenta, v.continut,
        fel=v.fel, autor=admin.get("nume"), restaurata_din=v.numar,
    )


@router.post("/perioade/{id_perioada}/implicita")
def seteaza_implicita(id_perioada: int, db: Session = Depends(get_db)) -> dict:
    p = db.get(Perioada, id_perioada)
    if p is None:
        raise HTTPException(404, "perioada nu există")
    # întâi le scoatem pe celelalte: indexul unic parțial permite o singură implicită
    for alta in db.scalars(select(Perioada).where(Perioada.implicita.is_(True))):
        alta.implicita = False
    db.flush()
    p.implicita = True
    db.commit()
    return perioade(db)
