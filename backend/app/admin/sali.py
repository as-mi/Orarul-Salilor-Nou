"""Panoul „Săli și rezervări”: blocarea permanentă a unei săli (nu mai apare la sălile libere)
și rezervările pe o dată sau săptămânale, care o scot din căutare doar în intervalul lor."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import Eveniment, Ora, RezervarePublic, RezervareSala, Sala
from ..db.vocabular import ZILE
from ..domain.calendar import se_suprapun
from ..public.calendar import publicuri_vizibile
from ..voluntari import verifica_departamente
from .deps import cere_admin, utilizator_conectat

router = APIRouter(prefix="/sali-admin", tags=["admin: săli și rezervări"])

Admin = Annotated[dict[str, Any], Depends(utilizator_conectat)]


class PublicIn(BaseModel):
    tip: Literal["conectati", "studenti", "an", "terminal", "spec", "rol", "dep"]
    valoare: str = Field(default="", max_length=60)


def publicuri_valide(public: bool, publicuri: list[PublicIn], ce: str) -> list[tuple[str, str]]:
    """Publicurile unui eveniment / unei rezervări private, fără dubluri; unul public n-are."""
    if public:
        return []
    rez: list[tuple[str, str]] = []
    for x in publicuri:
        cu_valoare = x.tip in ("an", "spec", "rol", "dep")
        v = x.valoare.strip() if cu_valoare else ""
        if cu_valoare and not v:
            raise HTTPException(422, "alege anul, specializarea, rolul sau departamentul")
        if (x.tip, v) not in rez:
            rez.append((x.tip, v))
    if not rez:
        raise HTTPException(422, f"{ce} are nevoie de cel puțin un grup care să-l vadă")
    return rez


publicuri_json = publicuri_vizibile


def publicuri_rezervari(db: Session, ids: list[int]) -> dict[int, list[RezervarePublic]]:
    rez: dict[int, list[RezervarePublic]] = {}
    for x in db.scalars(select(RezervarePublic).where(RezervarePublic.id_rezervare.in_(ids or [-1])).order_by(RezervarePublic.id)):
        rez.setdefault(x.id_rezervare, []).append(x)
    return rez


def rezervare_json(
    r: RezervareSala, sala: Sala, eveniment: Eveniment | None = None, publicuri: list[RezervarePublic] | None = None
) -> dict[str, Any]:
    return {
        "id": r.id, "id_sala": r.id_sala, "sala": sala.nume, "sala_slug": sala.slug,
        "data": r.data.isoformat(), "ora_inceput": r.ora_inceput.strftime("%H:%M"), "ora_sfarsit": r.ora_sfarsit.strftime("%H:%M"),
        "repeta_pana": r.repeta_pana.isoformat() if r.repeta_pana else None, "motiv": r.motiv,
        "id_eveniment": r.id_eveniment, "eveniment": eveniment.titlu if eveniment else None,
        "in_calendar": r.in_calendar, "in_orar_sala": r.in_orar_sala, "public": r.public,
        "publicuri": publicuri_json(publicuri or []),
    }


@router.get("")
def sali_si_rezervari(db: Session = Depends(get_db)) -> dict:
    """Sălile fizice (cu starea de blocare) și rezervările care nu s-au terminat încă."""
    azi = date.today()
    sali = {s.id_sala: s for s in db.scalars(select(Sala).order_by(Sala.nume))}
    rows = db.execute(
        select(RezervareSala, Eveniment)
        .outerjoin(Eveniment, Eveniment.id == RezervareSala.id_eveniment)
        .where(or_(RezervareSala.data >= azi, RezervareSala.repeta_pana >= azi))
        .order_by(RezervareSala.data, RezervareSala.ora_inceput)
    ).all()
    publicuri = publicuri_rezervari(db, [r.id for r, _ in rows])
    return {
        "sali": [
            {"id": s.id_sala, "slug": s.slug, "nume": s.nume, "tip": s.tip, "nr_locuri": s.nr_locuri, "blocata": s.blocata}
            for s in sali.values()
        ],
        "rezervari": [rezervare_json(r, sali[r.id_sala], e, publicuri.get(r.id)) for r, e in rows],
    }


class BlocareIn(BaseModel):
    blocata: bool


@router.put("/{sid}/blocata", dependencies=[Depends(cere_admin)])
def blocheaza(sid: int, body: BlocareIn, db: Session = Depends(get_db)) -> dict:
    s = db.get(Sala, sid)
    if s is None:
        raise HTTPException(404, "sala nu există")
    s.blocata = body.blocata
    db.commit()
    return {"id": s.id_sala, "blocata": s.blocata}


class RezervareIn(BaseModel):
    id_sala: int
    data: date
    ora_inceput: time
    ora_sfarsit: time
    repeta_pana: date | None = None
    motiv: str = Field(default="", max_length=160)
    #: Unde apare (în afară de panoul de admin) și cine o vede acolo.
    in_calendar: bool = False
    in_orar_sala: bool = False
    public: bool = True
    publicuri: list[PublicIn] = []
    #: Salvează chiar dacă se suprapune cu orarul sau cu altă rezervare.
    forteaza: bool = False


def conflicte(db: Session, r: RezervareSala, exclus: int | None = None) -> list[str]:
    """Ce ocupă deja sala când ar ține rezervarea: alte rezervări și orele din orarul afișat."""
    mesaje = []
    for alta in db.scalars(select(RezervareSala).where(RezervareSala.id_sala == r.id_sala, RezervareSala.id != (exclus or -1))):
        if se_suprapun(r, alta):
            cand = alta.data.strftime("%d.%m.%Y") + (" (săptămânal)" if alta.repeta_pana else "")
            mesaje.append(f"rezervarea „{alta.motiv or 'fără motiv'}” din {cand}, {alta.ora_inceput:%H:%M}–{alta.ora_sfarsit:%H:%M}")
    p = perioada_efectiva(db)
    if p is not None:
        zi = ZILE[r.data.weekday()]
        for o in db.scalars(
            select(Ora).where(
                Ora.id_perioada == p.id_perioada, Ora.id_sala == r.id_sala, Ora.zi_saptamana == zi,
                Ora.ora_inceput < r.ora_sfarsit, Ora.ora_sfarsit > r.ora_inceput,
            )
        ):
            mesaje.append(f"o oră din orar, {zi.lower()} {o.ora_inceput:%H:%M}–{o.ora_sfarsit:%H:%M}")
    return mesaje


@router.get("/libere")
def cauta_sali(
    data: date,
    ora_inceput: time,
    ora_sfarsit: time,
    repeta_pana: date | None = None,
    exclus: int | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Sălile fizice pentru formularul de rezervare: care sunt libere în intervalul cerut (fără
    ore din orar și fără alte rezervări) și, pentru celelalte, ce le ocupă."""
    if ora_inceput >= ora_sfarsit:
        raise HTTPException(422, "ora de început trebuie să fie înaintea celei de sfârșit")
    if repeta_pana is not None and repeta_pana < data:
        raise HTTPException(422, "data până la care se repetă e înaintea primei zile")
    rez = []
    for s in db.scalars(select(Sala).where(Sala.tip == "fizica").order_by(Sala.nume)):
        proba = RezervareSala(
            id_sala=s.id_sala, data=data, ora_inceput=ora_inceput, ora_sfarsit=ora_sfarsit,
            repeta_pana=repeta_pana if repeta_pana and repeta_pana != data else None,
        )
        c = conflicte(db, proba, exclus)
        rez.append({
            "id": s.id_sala, "nume": s.nume, "nr_locuri": s.nr_locuri, "blocata": s.blocata,
            "libera": not c, "conflicte": c[:3],
        })
    return {"sali": rez}


def valideaza(db: Session, body: RezervareIn) -> Sala:
    s = db.get(Sala, body.id_sala)
    if s is None:
        raise HTTPException(404, "sala nu există")
    if body.ora_inceput >= body.ora_sfarsit:
        raise HTTPException(422, "ora de început trebuie să fie înaintea celei de sfârșit")
    if body.repeta_pana is not None and body.repeta_pana < body.data:
        raise HTTPException(422, "data până la care se repetă e înaintea primei zile")
    return s


def aplica(db: Session, r: RezervareSala, body: RezervareIn, exclus: int | None = None) -> None:
    r.id_sala, r.data, r.ora_inceput, r.ora_sfarsit = body.id_sala, body.data, body.ora_inceput, body.ora_sfarsit
    r.repeta_pana = body.repeta_pana if body.repeta_pana and body.repeta_pana != body.data else None
    r.motiv = " ".join(body.motiv.split())
    r.in_calendar, r.in_orar_sala, r.public = body.in_calendar, body.in_orar_sala, body.public
    if not body.forteaza and (c := conflicte(db, r, exclus)):
        raise HTTPException(409, "Sala e deja ocupată: " + "; ".join(c[:3]) + (f" și încă {len(c) - 3}" if len(c) > 3 else ""))


@router.post("/rezervari")
def creeaza_rezervare(body: RezervareIn, admin: Admin, db: Session = Depends(get_db)) -> dict:
    s = valideaza(db, body)
    r = RezervareSala(creata_de=admin.get("nume") or "admin", creata_la=datetime.now())
    publicuri = publicuri_valide(body.public, body.publicuri, "o rezervare privată")
    verifica_departamente(db, publicuri)
    aplica(db, r, body)
    db.add(r)
    db.flush()
    return _cu_publicuri(db, r, s, publicuri)


def _cu_publicuri(db: Session, r: RezervareSala, s: Sala, publicuri: list[tuple[str, str]]) -> dict:
    db.execute(delete(RezervarePublic).where(RezervarePublic.id_rezervare == r.id))
    db.add_all(RezervarePublic(id_rezervare=r.id, tip=t, valoare=v) for t, v in publicuri)
    db.commit()
    return rezervare_json(r, s, None, publicuri_rezervari(db, [r.id]).get(r.id))


@router.put("/rezervari/{rid}")
def modifica_rezervare(rid: int, body: RezervareIn, db: Session = Depends(get_db)) -> dict:
    r = db.get(RezervareSala, rid)
    if r is None:
        raise HTTPException(404, "rezervarea nu există")
    if r.id_eveniment is not None:
        raise HTTPException(409, "rezervarea e a unui eveniment din calendar: modific-o din calendar")
    s = valideaza(db, body)
    publicuri = publicuri_valide(body.public, body.publicuri, "o rezervare privată")
    verifica_departamente(db, publicuri)
    with db.no_autoflush:
        aplica(db, r, body, exclus=rid)
    return _cu_publicuri(db, r, s, publicuri)


@router.delete("/rezervari/{rid}")
def sterge_rezervare(rid: int, db: Session = Depends(get_db)) -> dict:
    r = db.get(RezervareSala, rid)
    if r is None:
        raise HTTPException(404, "rezervarea nu există")
    if r.id_eveniment is not None:
        raise HTTPException(409, "rezervarea e a unui eveniment din calendar: scoate sala din eveniment")
    db.execute(delete(RezervarePublic).where(RezervarePublic.id_rezervare == rid))
    db.delete(r)
    db.commit()
    return {"ok": True}

