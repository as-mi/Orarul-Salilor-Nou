"""Calendarul ASMI public: grila unei luni (cu săptămânile academice) și evenimentele pe care
le poate vedea cine se uită. Evenimentele private se arată doar publicurilor lor: anul de
studiu și „an terminal” vin din grupa salvată în „Orarul meu”, restul din rolurile Keycloak."""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..db.engine import get_db
from ..db.interogari import calendar_academic
from ..db.models import Eveniment, EvenimentPublic, Grupa, RezervarePublic, RezervareSala, Sala, User
from ..db.vocabular import ROLURI_CALENDAR
from ..domain.calendar import Profil, Public, rezervare_in_ziua, vede

router = APIRouter(prefix="/api/calendar", tags=["calendar ASMI"])

NIVELURI_AN = {"licenta": "Licență", "master": "Master"}


def nivel_grupe(grupe: dict[int, Grupa]) -> dict[int, str]:
    """„master” pentru grupele agățate direct de o specializare, „licenta” în rest (ca în optiuni)."""
    return {
        gid: "master" if g.parinte in grupe and grupe[g.parinte].tip == "specializare" else "licenta"
        for gid, g in grupe.items()
    }


def profil_curent(request: Request, db: Session) -> Profil:
    s = utilizator_curent(request)
    if not s:
        return Profil()
    baza: dict[str, Any] = {"logat": True, "admin": bool(s.get("e_admin")), "roluri": frozenset(s.get("roluri_realm") or [])}
    u = db.scalar(select(User).where(User.sso_sub == str(s.get("sub") or "")))
    g = db.get(Grupa, u.id_grupa) if u and u.id_grupa else None
    if g is None or g.an_studiu is None:
        return Profil(**baza)
    grupe = {x.id_grupa: x for x in db.scalars(select(Grupa).where(Grupa.an_universitar == g.an_universitar))}
    niveluri = nivel_grupe(grupe)
    nivel = niveluri[g.id_grupa]
    ultimul = max(
        (x.an_studiu for x in grupe.values()
         if x.tip == "grupa" and x.an_studiu and x.specializare == g.specializare and niveluri[x.id_grupa] == nivel),
        default=g.an_studiu,
    )
    return Profil(**baza, nivel=nivel, an_studiu=g.an_studiu, terminal=g.an_studiu >= ultimul)


def eticheta_public(tip: str, valoare: str) -> str:
    if tip == "conectati":
        return "Conectați"
    if tip == "terminal":
        return "An terminal"
    if tip == "an":
        nivel, _, an = valoare.partition(":")
        return f"{NIVELURI_AN.get(nivel, nivel)} anul {an}"
    return ROLURI_CALENDAR.get(valoare, valoare)


def evenimente_in(db: Session, de: datetime, pana: datetime) -> list[dict[str, Any]]:
    """Toate evenimentele care ating intervalul, cu publicurile și sala rezervată (dacă au)."""
    evs = list(db.scalars(
        select(Eveniment).where(Eveniment.inceput <= pana, Eveniment.sfarsit >= de).order_by(Eveniment.inceput, Eveniment.id)
    ))
    ids = [e.id for e in evs] or [-1]
    publicuri: dict[int, list[EvenimentPublic]] = {}
    for x in db.scalars(select(EvenimentPublic).where(EvenimentPublic.id_eveniment.in_(ids)).order_by(EvenimentPublic.id)):
        publicuri.setdefault(x.id_eveniment, []).append(x)
    sali = {
        r.id_eveniment: (r, s)
        for r, s in db.execute(
            select(RezervareSala, Sala).join(Sala, Sala.id_sala == RezervareSala.id_sala).where(RezervareSala.id_eveniment.in_(ids))
        )
    }
    return [eveniment_json(e, publicuri.get(e.id, []), sali.get(e.id)) for e in evs]


def eveniment_json(e: Eveniment, publicuri: list[EvenimentPublic], rez: tuple[RezervareSala, Sala] | None) -> dict[str, Any]:
    return {
        "id": e.id, "titlu": e.titlu, "descriere": e.descriere,
        "inceput": e.inceput.isoformat(timespec="minutes"), "sfarsit": e.sfarsit.isoformat(timespec="minutes"),
        "toata_ziua": e.toata_ziua, "loc": e.loc, "categorie": e.categorie, "public": e.public, "rezervare": None,
        "sala": {"id": rez[1].id_sala, "nume": rez[1].nume, "slug": rez[1].slug} if rez else None,
        "publicuri": [{"tip": x.tip, "valoare": x.valoare, "eticheta": eticheta_public(x.tip, x.valoare)} for x in publicuri],
    }


def rezervari_afisate(
    db: Session, start: date, sfarsit: date, unde: str, id_sala: int | None = None
) -> list[tuple[RezervareSala, Sala, list[RezervarePublic]]]:
    """Rezervările din panoul de admin (nu cele ale evenimentelor) care se arată `unde`
    („in_calendar” / „in_orar_sala”) și se țin cel puțin o dată între start și sfarsit."""
    q = (
        select(RezervareSala, Sala)
        .join(Sala, Sala.id_sala == RezervareSala.id_sala)
        .where(
            RezervareSala.id_eveniment.is_(None), getattr(RezervareSala, unde).is_(True), RezervareSala.data <= sfarsit,
            or_(RezervareSala.data >= start, RezervareSala.repeta_pana >= start),
        )
        .order_by(RezervareSala.data, RezervareSala.ora_inceput)
    )
    if id_sala is not None:
        q = q.where(RezervareSala.id_sala == id_sala)
    rows = db.execute(q).all()
    publicuri: dict[int, list[RezervarePublic]] = {}
    for x in db.scalars(select(RezervarePublic).where(RezervarePublic.id_rezervare.in_([r.id for r, _ in rows] or [-1]))):
        publicuri.setdefault(x.id_rezervare, []).append(x)
    return [(r, s, publicuri.get(r.id, [])) for r, s in rows]


def publicuri_vizibile(publicuri: list[Any]) -> list[dict[str, str]]:
    return [{"tip": x.tip, "valoare": x.valoare, "eticheta": eticheta_public(x.tip, x.valoare)} for x in publicuri]


def rezervari_ca_evenimente(db: Session, start: date, sfarsit: date) -> list[dict[str, Any]]:
    """Fiecare apariție a unei rezervări arătate în calendar, ca un „eveniment” de o zi."""
    rez = []
    for r, s, publicuri in rezervari_afisate(db, start, sfarsit, "in_calendar"):
        zi = max(start, r.data)
        while zi <= min(sfarsit, r.repeta_pana or r.data):
            if rezervare_in_ziua(r, zi):
                rez.append({
                    "id": f"r{r.id}-{zi.isoformat()}", "rezervare": r.id,
                    "titlu": r.motiv or f"Sala {s.nume} rezervată", "descriere": None,
                    "inceput": datetime.combine(zi, r.ora_inceput).isoformat(timespec="minutes"),
                    "sfarsit": datetime.combine(zi, r.ora_sfarsit).isoformat(timespec="minutes"),
                    "toata_ziua": False, "loc": None, "categorie": "rezervare", "public": r.public,
                    "sala": {"id": s.id_sala, "nume": s.nume, "slug": s.slug},
                    "publicuri": publicuri_vizibile(publicuri),
                })
            zi += timedelta(days=1)
    return rez


def grila_luna(luna: str) -> tuple[date, date, date]:
    """(prima zi a lunii, lunea de început a grilei, duminica de sfârșit)."""
    if not re.fullmatch(r"\d{4}-\d{2}", luna):
        raise HTTPException(422, "luna trebuie să fie de forma 2026-11")
    try:
        prima = date(int(luna[:4]), int(luna[5:]), 1)
    except ValueError as e:
        raise HTTPException(422, "lună inexistentă") from e
    urmatoarea = date(prima.year + prima.month // 12, prima.month % 12 + 1, 1)
    ultima = urmatoarea - timedelta(days=1)
    return prima, prima - timedelta(days=prima.weekday()), ultima + timedelta(days=6 - ultima.weekday())


def saptamani_grila(db: Session, start: date, sfarsit: date) -> list[dict[str, Any]]:
    """Un rând pe săptămâna calendaristică, cu numărul academic al primei zile care îl are."""
    cal = calendar_academic(db)
    rez = []
    luni = start
    while luni <= sfarsit:
        s = next((x for k in range(7) if (x := cal.saptamana(luni + timedelta(days=k))) is not None), None)
        rez.append({
            "luni": luni.isoformat(),
            "numar": s.numar if s else None,
            "paritate": s.paritate.value if s else None,
        })
        luni += timedelta(days=7)
    return rez


@router.get("")
def calendar_luna(request: Request, luna: str = Query(..., max_length=7), db: Session = Depends(get_db)) -> dict:
    prima, start, sfarsit = grila_luna(luna)
    profil = profil_curent(request, db)
    toate = evenimente_in(db, datetime.combine(start, time.min), datetime.combine(sfarsit, time.max))
    toate = sorted(toate + rezervari_ca_evenimente(db, start, sfarsit), key=lambda e: e["inceput"])
    vizibile = [
        e for e in toate
        if vede(e["public"], [Public(p["tip"], p["valoare"]) for p in e["publicuri"]], profil)
    ]
    return {
        "luna": prima.strftime("%Y-%m"),
        "start": start.isoformat(),
        "sfarsit": sfarsit.isoformat(),
        "saptamani": saptamani_grila(db, start, sfarsit),
        "evenimente": vizibile,
        "admin": profil.admin,
    }
