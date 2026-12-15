"""Panoul „Calendar ASMI”: evenimentele publice sau pentru anumite grupuri, opțional cu o sală
a facultății rezervată (rezervarea legată ține pasul cu evenimentul și dispare odată cu el)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import Eveniment, EvenimentPublic, Grupa, RezervareSala, Sala
from ..db.vocabular import CATEGORII_EVENIMENT, ROLURI_CALENDAR
from ..public.calendar import NIVELURI_AN, evenimente_in, nivel_grupe
from .deps import utilizator_conectat
from .sali import PublicIn, conflicte, publicuri_valide

router = APIRouter(prefix="/calendar", tags=["admin: calendar ASMI"])

Admin = Annotated[dict[str, Any], Depends(utilizator_conectat)]


@router.get("/optiuni")
def optiuni(db: Session = Depends(get_db)) -> dict:
    """Ce se poate alege în formular: categoriile, anii de studiu existenți, rolurile propuse."""
    p = perioada_efectiva(db)
    ani: set[tuple[str, int]] = set()
    if p is not None:
        grupe = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ))}
        niveluri = nivel_grupe(grupe)
        ani = {(niveluri[g.id_grupa], g.an_studiu) for g in grupe.values() if g.tip == "grupa" and g.an_studiu}
    return {
        "categorii": CATEGORII_EVENIMENT,
        "ani": [
            {"valoare": f"{n}:{a}", "eticheta": f"{NIVELURI_AN[n]} anul {a}"}
            for n, a in sorted(ani, key=lambda x: (x[0] != "licenta", x[1]))
        ],
        "roluri": [{"valoare": k, "eticheta": v} for k, v in ROLURI_CALENDAR.items()],
        "sali": [
            {"id": s.id_sala, "nume": s.nume}
            for s in db.scalars(select(Sala).where(Sala.tip == "fizica").order_by(Sala.nume))
        ],
    }


@router.get("")
def evenimente(de: date = Query(...), pana: date = Query(...), db: Session = Depends(get_db)) -> list[dict]:
    """Toate evenimentele din interval, și cele private (adminul le vede pe toate)."""
    return evenimente_in(db, datetime.combine(de, time.min), datetime.combine(pana, time.max))


class EvenimentIn(BaseModel):
    titlu: str = Field(min_length=1, max_length=160)
    descriere: str | None = Field(default=None, max_length=4000)
    inceput: datetime
    sfarsit: datetime
    toata_ziua: bool = False
    loc: str | None = Field(default=None, max_length=160)
    categorie: str = "activitate"
    public: bool = True
    publicuri: list[PublicIn] = []
    #: Sală a facultății rezervată pe durata evenimentului (doar pentru evenimente de o zi).
    id_sala: int | None = None
    forteaza: bool = False


def _normalizeaza(body: EvenimentIn) -> tuple[datetime, datetime, list[tuple[str, str]]]:
    if body.categorie not in CATEGORII_EVENIMENT:
        raise HTTPException(422, "categorie necunoscută")
    a, b = body.inceput.replace(second=0, microsecond=0, tzinfo=None), body.sfarsit.replace(second=0, microsecond=0, tzinfo=None)
    if body.toata_ziua:
        a, b = datetime.combine(a.date(), time.min), datetime.combine(b.date(), time(23, 59))
    if b < a or (not body.toata_ziua and b == a):
        raise HTTPException(422, "sfârșitul trebuie să fie după început")
    return a, b, publicuri_valide(body.public, body.publicuri, "un eveniment privat")


def _salveaza(db: Session, e: Eveniment, body: EvenimentIn, admin: dict[str, Any]) -> dict:
    a, b, publicuri = _normalizeaza(body)
    if body.id_sala is not None:
        if db.get(Sala, body.id_sala) is None:
            raise HTTPException(404, "sala nu există")
        if a.date() != b.date():
            raise HTTPException(422, "o sală se poate rezerva doar pentru un eveniment de o singură zi")
    e.titlu = " ".join(body.titlu.split())
    e.descriere = (body.descriere or "").strip() or None
    e.inceput, e.sfarsit, e.toata_ziua = a, b, body.toata_ziua
    e.loc = None if body.id_sala is not None else ((body.loc or "").strip() or None)
    e.categorie, e.public = body.categorie, body.public
    if e.id is None:
        db.add(e)
    db.flush()

    db.execute(delete(EvenimentPublic).where(EvenimentPublic.id_eveniment == e.id))
    db.add_all(EvenimentPublic(id_eveniment=e.id, tip=t, valoare=v) for t, v in publicuri)

    rez = db.scalar(select(RezervareSala).where(RezervareSala.id_eveniment == e.id))
    if body.id_sala is None:
        if rez is not None:
            db.delete(rez)
    else:
        if rez is None:
            rez = RezervareSala(id_eveniment=e.id, creata_de=admin.get("nume") or "admin", creata_la=datetime.now())
            db.add(rez)
        rez.id_sala, rez.data, rez.repeta_pana = body.id_sala, a.date(), None
        rez.ora_inceput = a.time()
        rez.ora_sfarsit = b.time() if b.time() > a.time() else time(23, 59)
        rez.motiv = e.titlu[:160]
        db.flush()
        if not body.forteaza and (c := conflicte(db, rez, exclus=rez.id)):
            db.rollback()
            raise HTTPException(409, "Sala e deja ocupată: " + "; ".join(c[:3]))
    db.commit()
    return next(x for x in evenimente_in(db, a - timedelta(seconds=1), b) if x["id"] == e.id)


@router.post("")
def creeaza(body: EvenimentIn, admin: Admin, db: Session = Depends(get_db)) -> dict:
    return _salveaza(db, Eveniment(creat_de=admin.get("nume") or "admin", creat_la=datetime.now()), body, admin)


@router.put("/{eid}")
def modifica(eid: int, body: EvenimentIn, admin: Admin, db: Session = Depends(get_db)) -> dict:
    e = db.get(Eveniment, eid)
    if e is None:
        raise HTTPException(404, "evenimentul nu există")
    return _salveaza(db, e, body, admin)


@router.delete("/{eid}")
def sterge(eid: int, db: Session = Depends(get_db)) -> dict:
    e = db.get(Eveniment, eid)
    if e is None:
        raise HTTPException(404, "evenimentul nu există")
    db.execute(delete(RezervareSala).where(RezervareSala.id_eveniment == eid))
    db.execute(delete(EvenimentPublic).where(EvenimentPublic.id_eveniment == eid))
    db.delete(e)
    db.commit()
    return {"ok": True}
