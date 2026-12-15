"""Acțiunea „Structura anului”: calendarul anului universitar și săptămânile rezultate."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import ca_perioade, perioade_an
from ..db.models import StructuraAn
from ..db.vocabular import FELURI_PERIOADA, PENTRU, SAPTAMANI_PE_SEMESTRU
from ..domain.an_universitar import ani_de_urmarit, limite_an, stare_termen, valideaza_an
from ..domain.saptamani import ce_lipseste, saptamani_pe_semestre

router = APIRouter(tags=["admin: structura anului"])


class PerioadaIn(BaseModel):
    an_univ: str
    fel: str
    semestru: int | None = None
    nume: str | None = Field(default=None, max_length=80)
    data_inceput: date
    data_sfarsit: date
    saptamana: int | None = None
    pentru: str = "toti"


def _valideaza(p: PerioadaIn) -> list[str]:
    erori: list[str] = []
    try:
        minim, maxim = limite_an(p.an_univ)
    except ValueError as e:
        return [str(e)]
    if p.fel not in FELURI_PERIOADA:
        erori.append(f"felul trebuie să fie unul din {', '.join(FELURI_PERIOADA)}")
    if p.pentru not in PENTRU:
        erori.append(f"„pentru” trebuie să fie unul din {', '.join(PENTRU)}")
    if p.semestru not in (None, 1, 2):
        erori.append("semestrul trebuie să fie 1, 2 sau gol (tot anul)")
    if p.fel == "didactica" and p.semestru is None:
        erori.append("activitatea didactică trebuie să aibă semestrul")
    if p.data_inceput > p.data_sfarsit:
        erori.append("data de început trebuie să fie înaintea celei de sfârșit")
    if not (minim <= p.data_inceput and p.data_sfarsit <= maxim):
        erori.append(
            f"perioadele anului {p.an_univ} trebuie să cadă între {minim:%d.%m.%Y} și {maxim:%d.%m.%Y}"
        )
    if p.saptamana is not None:
        if p.fel != "didactica":
            erori.append("săptămâna explicită se poate pune doar la activitatea didactică")
        elif not 1 <= p.saptamana <= SAPTAMANI_PE_SEMESTRU:
            erori.append(f"săptămâna trebuie să fie între 1 și {SAPTAMANI_PE_SEMESTRU}")
    return erori


def _structura(db: Session, an: str) -> dict:
    try:
        minim, maxim = limite_an(an)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    randuri = perioade_an(db, an)
    perioade = ca_perioade(randuri)
    lipsa = ce_lipseste(perioade)
    t = stare_termen(an, date.today(), configurat=not lipsa)
    return {
        "an": an,
        "limite": {"min": minim.isoformat(), "max": maxim.isoformat()},
        "perioade": [
            {
                "id": r.id,
                "fel": r.fel,
                "semestru": r.semestru,
                "nume": r.nume,
                "data_inceput": r.data_inceput.isoformat(),
                "data_sfarsit": r.data_sfarsit.isoformat(),
                "saptamana": r.saptamana,
                "pentru": r.pentru,
            }
            for r in randuri
        ],
        "lipsa": lipsa,
        "configurat": not lipsa,
        "saptamani": [
            {
                "semestru": s.semestru,
                "numar": s.numar,
                "paritate": s.paritate.value,
                "intervale": [[a.isoformat(), b.isoformat()] for a, b in s.intervale],
                "zile": s.zile,
            }
            for s in saptamani_pe_semestre(perioade)
        ],
        "termen": _termen(t),
        "vocabular": {"feluri": FELURI_PERIOADA, "pentru": PENTRU},
    }


def _termen(t) -> dict:  # noqa: ANN001
    return {
        "an": t.an,
        "termen": t.termen.isoformat(),
        "zile_ramase": t.zile_ramase,
        "configurat": t.configurat,
        "stare": t.stare,
    }


def termene(db: Session, azi: date) -> list[dict]:
    """Starea termenului pentru anii care contează azi (folosit și de Overview)."""
    return [
        _termen(stare_termen(an, azi, configurat=not ce_lipseste(ca_perioade(perioade_an(db, an)))))
        for an in ani_de_urmarit(azi)
    ]


@router.get("/structura/ani")
def ani(db: Session = Depends(get_db)) -> dict:
    azi = date.today()
    din_baza = set(db.scalars(select(StructuraAn.an_univ).distinct()))
    toti = sorted(din_baza | set(ani_de_urmarit(azi)), reverse=True)
    return {
        "azi": azi.isoformat(),
        "ani": [
            {"an": an, "lipsa": ce_lipseste(ca_perioade(perioade_an(db, an)))} for an in toti
        ],
        "termene": termene(db, azi),
    }


@router.get("/structura")
def structura(an: str = Query(...), db: Session = Depends(get_db)) -> dict:
    return _structura(db, an)


def _salveaza(db: Session, rand: StructuraAn, p: PerioadaIn) -> dict:
    if erori := _valideaza(p):
        raise HTTPException(422, "; ".join(erori))
    rand.an_univ = p.an_univ
    rand.fel = p.fel
    rand.semestru = p.semestru
    rand.nume = (p.nume or "").strip() or None
    rand.data_inceput = p.data_inceput
    rand.data_sfarsit = p.data_sfarsit
    rand.saptamana = p.saptamana
    rand.pentru = p.pentru
    db.add(rand)
    db.commit()
    return _structura(db, p.an_univ)


@router.post("/structura/perioade")
def adauga(p: PerioadaIn, db: Session = Depends(get_db)) -> dict:
    return _salveaza(db, StructuraAn(), p)


@router.put("/structura/perioade/{id_perioada}")
def modifica(id_perioada: int, p: PerioadaIn, db: Session = Depends(get_db)) -> dict:
    rand = db.get(StructuraAn, id_perioada)
    if rand is None:
        raise HTTPException(404, "perioada nu există")
    return _salveaza(db, rand, p)


@router.delete("/structura/perioade/{id_perioada}")
def sterge(id_perioada: int, db: Session = Depends(get_db)) -> dict:
    rand = db.get(StructuraAn, id_perioada)
    if rand is None:
        raise HTTPException(404, "perioada nu există")
    an = rand.an_univ
    db.delete(rand)
    db.commit()
    return _structura(db, an)


__all__ = ["router", "termene", "valideaza_an"]
