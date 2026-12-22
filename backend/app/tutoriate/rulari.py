"""Rulările planificării (#31): pornirea (fără dubluri), starea, rezultatul, anularea.
Execuția e asincronă, în worker (`worker.py`)."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..admin.deps import utilizator_conectat
from ..db.engine import get_db
from ..db.models import CampanieTutoriate, Materie, TutoriatPlanificare
from ..domain.tutoriate import TranzitieRefuzata, verifica_pozitii_acoperite
from . import schema as s
from .campanie import campania, pozitii_fara_tutor

router = APIRouter()

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]
IN_LUCRU = ("in_asteptare", "ruleaza")


def descrie_rulare(r: TutoriatPlanificare) -> s.Rulare:
    return s.Rulare(
        id=r.id, stare=r.stare, progres=r.progres, mesaj=r.mesaj, creat_la=r.creat_la, terminat_la=r.terminat_la,
        rezultat=s.RezultatPlanificare.model_validate_json(r.rezultat) if r.rezultat else None,
    )


def ultima_rulare(db: Session, id_campanie: int, *, terminata: bool = False) -> TutoriatPlanificare | None:
    q = select(TutoriatPlanificare).where(TutoriatPlanificare.id_campanie == id_campanie)
    if terminata:
        q = q.where(TutoriatPlanificare.stare == "terminata", TutoriatPlanificare.rezultat.isnot(None))
    return db.scalar(q.order_by(TutoriatPlanificare.id.desc()).limit(1))


def _rularea(db: Session, id_rulare: int) -> TutoriatPlanificare:
    r = db.get(TutoriatPlanificare, id_rulare)
    if r is None:
        raise HTTPException(404, "rularea nu există")
    return r


def _nume_pozitii(db: Session, pozitii: list) -> list[str]:  # noqa: ANN001
    return [f"{(db.get(Materie, p.id_materie) or Materie(nume='?')).nume} ({p.specializare} {p.an_studiu})" for p in pozitii]


@router.post("/planificare", response_model=s.Rulare)
def porneste_planificarea(body: s.PornireRulare, sesiune: Sesiune, db: Session = Depends(get_db)) -> s.Rulare:
    c = campania(db, body.id_campanie)
    if c.stare != "selectie_si_planificare":
        raise HTTPException(422, "planificarea se rulează în etapa de selecție și planificare")
    in_lucru = db.scalar(select(TutoriatPlanificare).where(
        TutoriatPlanificare.id_campanie == c.id_campanie, TutoriatPlanificare.stare.in_(IN_LUCRU),
    ).limit(1))
    if in_lucru is not None:
        # o rulare pornită de două ori nu se dublează
        return descrie_rulare(in_lucru)
    try:
        verifica_pozitii_acoperite(_nume_pozitii(db, pozitii_fara_tutor(db, c.id_campanie)), body.confirmat)
    except TranzitieRefuzata as e:
        raise HTTPException(422, str(e)) from e
    r = TutoriatPlanificare(
        id_campanie=c.id_campanie, limita_secunde=body.limita_secunde,
        fixate=json.dumps([f.model_dump() for f in body.fixate]), creat_la=datetime.now(),
        creat_de=(sesiune.get("nume") or sesiune.get("email") or "responsabil")[:120], mesaj="în coadă",
    )
    db.add(r)
    db.commit()
    return descrie_rulare(r)


@router.get("/planificare/{id_rulare}", response_model=s.Rulare)
def rularea(id_rulare: int, db: Session = Depends(get_db)) -> s.Rulare:
    return descrie_rulare(_rularea(db, id_rulare))


@router.get("/campanie/{id_campanie}/planificare", response_model=s.Rulare | None)
def ultima(id_campanie: int, db: Session = Depends(get_db)) -> s.Rulare | None:
    r = ultima_rulare(db, campania(db, id_campanie).id_campanie)
    return descrie_rulare(r) if r else None


@router.post("/planificare/{id_rulare}/anuleaza", response_model=s.Rulare)
def anuleaza(id_rulare: int, db: Session = Depends(get_db)) -> s.Rulare:
    r = _rularea(db, id_rulare)
    # condiționat: dacă worker-ul a luat-o între timp, rămâne doar semnalul de anulare
    db.execute(update(TutoriatPlanificare).where(TutoriatPlanificare.id == id_rulare, TutoriatPlanificare.stare == "in_asteptare")
               .values(stare="anulata", terminat_la=datetime.now(), mesaj="anulată înainte să pornească"))
    db.execute(update(TutoriatPlanificare).where(TutoriatPlanificare.id == id_rulare, TutoriatPlanificare.stare.in_(IN_LUCRU))
               .values(anulare=True))
    db.commit()
    db.refresh(r)
    return descrie_rulare(r)


def de_gestionat_din_ultima(db: Session, c: CampanieTutoriate) -> int | None:
    r = ultima_rulare(db, c.id_campanie, terminata=True)
    if r is None:
        return None
    return sum(1 for a in json.loads(r.rezultat).get("acoperire", []) if a.get("de_gestionat"))
