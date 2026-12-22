"""Overview-ul panoului de admin: pentru fiecare secțiune, în ordinea din meniu, doar ce cere
atenție sau ce urmează. O secțiune la care contul n-are drept vine `null` (nici nu se afișează)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import (
    CitireWeb,
    DepartamentPresetat,
    Eveniment,
    Grupa,
    Materie,
    Ora,
    Profesor,
    RezervareSala,
    Sala,
    SursaOrar,
    TemaInterfata,
    User,
)
from ..domain.calendar import rezervare_in_ziua
from ..interfata import teme_pe_zi
from ..permisiuni import drepturi
from ..voluntari import departamente
from .deps import Sesiune, utilizator_conectat
from .sesizari import numar_noi
from .structura import termene
from .voluntari import e_voluntar

router = APIRouter(tags=["admin: overview"])

#: Câte elemente arată listele „urmează” și pe câte zile înainte se uită la rezervări.
MAX_URMATOARE = 4
ZILE_REZERVARI = 14


def _citire(db: Session) -> dict[str, Any]:
    ultima = db.scalar(select(CitireWeb).order_by(CitireWeb.creat_la.desc()).limit(1))
    in_lucru = db.scalar(
        select(func.count()).select_from(CitireWeb).where(CitireWeb.stare.in_(("asteapta", "ruleaza")))
    ) or 0
    return {
        "in_lucru": in_lucru,
        "ultima": (
            {
                "id": ultima.id_citire,
                "an": ultima.an_univ,
                "semestru": ultima.semestru,
                "stare": ultima.stare,
                "creat_la": ultima.creat_la.isoformat(timespec="minutes"),
                "terminat_la": ultima.terminat_la.isoformat(timespec="minutes") if ultima.terminat_la else None,
            }
            if ultima
            else None
        ),
    }


def _sali(db: Session, azi: date) -> dict[str, Any]:
    rows = db.execute(
        select(RezervareSala, Sala.nume, Eveniment.titlu)
        .join(Sala, Sala.id_sala == RezervareSala.id_sala)
        .outerjoin(Eveniment, Eveniment.id == RezervareSala.id_eveniment)
        .where(or_(RezervareSala.data >= azi, RezervareSala.repeta_pana >= azi))
    ).all()
    aparitii = []
    for zi in (azi + timedelta(days=i) for i in range(ZILE_REZERVARI)):
        for r, sala, titlu in rows:
            if rezervare_in_ziua(r, zi):
                aparitii.append((zi, r.ora_inceput, sala, titlu or r.motiv or None, r.ora_sfarsit))
    aparitii.sort(key=lambda a: (a[0], a[1], a[2]))
    blocate = db.scalar(select(func.count()).select_from(Sala).where(Sala.blocata.is_(True))) or 0
    return {
        "azi": sum(1 for a in aparitii if a[0] == azi),
        "blocate": blocate,
        "urmatoare": [
            {"data": zi.isoformat(), "de": de.strftime("%H:%M"), "pana": pana.strftime("%H:%M"), "sala": sala, "motiv": motiv}
            for zi, de, sala, motiv, pana in aparitii[:MAX_URMATOARE]
        ],
    }


def _calendar(db: Session, acum: datetime) -> dict[str, Any]:
    urmatoare = db.scalars(
        select(Eveniment).where(Eveniment.sfarsit >= acum).order_by(Eveniment.inceput, Eveniment.id).limit(MAX_URMATOARE)
    ).all()
    inceput_luna = acum.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    luna_viitoare = (inceput_luna + timedelta(days=32)).replace(day=1)
    in_luna = db.scalar(
        select(func.count()).select_from(Eveniment).where(Eveniment.inceput < luna_viitoare, Eveniment.sfarsit >= inceput_luna)
    ) or 0
    return {
        "luna": in_luna,
        "urmatoare": [
            {
                "id": e.id,
                "titlu": e.titlu,
                "inceput": e.inceput.isoformat(timespec="minutes"),
                "toata_ziua": e.toata_ziua,
                "fara_sfarsit": not e.toata_ziua and e.sfarsit == e.inceput,
                "public": e.public,
            }
            for e in urmatoare
        ],
    }


def _voluntari(db: Session) -> dict[str, Any]:
    """Câți voluntari are fiecare departament (în ordinea lor), câți n-au încă unul și câte
    presetări din import așteaptă prima conectare."""
    pe_dep = dict(db.execute(select(User.id_departament, func.count()).where(e_voluntar()).group_by(User.id_departament)).all())
    return {
        "total": sum(pe_dep.values()),
        "fara": pe_dep.get(None, 0),
        "departamente": [
            {"id": d.id, "nume": d.nume, "culoare": d.culoare, "n": pe_dep.get(d.id, 0)}
            for d in departamente(db)
            if d.activ or pe_dep.get(d.id)
        ],
        "presetate": db.scalar(select(func.count()).select_from(DepartamentPresetat)) or 0,
    }


def _utilizatori(db: Session) -> dict[str, Any]:
    pe_rol = dict(db.execute(select(User.rol, func.count()).group_by(User.rol)).all())
    return {"total": sum(pe_rol.values()), "pe_rol": pe_rol}


def _nume_teme(db: Session, zi: date) -> dict[str, str | None]:
    t = teme_pe_zi(db, zi)
    return {z: (t[z] or {}).get("nume") for z in ("fundal", "footer")}


def _urmatoarea_aniversare(d: date, azi: date) -> date:
    """Următoarea zi (după azi) cu aceeași lună și zi ca `d`; 29 februarie → 1 martie în anii nebisecți."""
    for an in (azi.year, azi.year + 1, azi.year + 2):
        try:
            x = date(an, d.month, d.day)
        except ValueError:
            x = date(an, 3, 1)
        if x > azi:
            return x
    return azi + timedelta(days=366)


def _interfata(db: Session, azi: date) -> dict[str, Any]:
    acum = _nume_teme(db, azi)
    # tema se poate schimba doar când începe sau se termină una: verificăm doar zilele acelea
    candidati: set[date] = set()
    for t in db.scalars(select(TemaInterfata).where(TemaInterfata.activa.is_(True))):
        for d in (t.de_la, t.pana_la + timedelta(days=1)):
            if t.anual:
                candidati.add(_urmatoarea_aniversare(d, azi))
            elif d > azi:
                candidati.add(d)
    urmatoarea = None
    for zi in sorted(candidati):
        dupa = _nume_teme(db, zi)
        if dupa != acum:
            urmatoarea = {"data": zi.isoformat(), **dupa}
            break
    return {**acum, "urmatoarea": urmatoarea}


def _incarcare(db: Session) -> dict[str, Any]:
    def numar(model) -> int:  # noqa: ANN001
        return db.scalar(select(func.count()).select_from(model)) or 0

    efectiva = perioada_efectiva(db)
    ultimul = db.scalar(select(SursaOrar).order_by(SursaOrar.ingestat_la.desc().nulls_last()).limit(1))
    return {
        "perioada": (
            {"an": efectiva.an_univ, "semestru": efectiva.semestru, "implicita": efectiva.implicita} if efectiva else None
        ),
        "ultimul_import": (
            {
                "an": ultimul.an_univ,
                "semestru": ultimul.semestru,
                "sursa": ultimul.url,
                "ingestat_la": ultimul.ingestat_la.isoformat() if ultimul.ingestat_la else None,
            }
            if ultimul
            else None
        ),
        "numere": {
            "ore": numar(Ora),
            "grupe": numar(Grupa),
            "sali": numar(Sala),
            "profesori": numar(Profesor),
            "materii": numar(Materie),
        },
    }


@router.get("/overview")
def overview(sesiune: Sesiune = Depends(utilizator_conectat), db: Session = Depends(get_db)) -> dict:
    d = drepturi(db, sesiune)
    acum = datetime.now()
    azi = acum.date()
    return {
        "citire": _citire(db) if d.poate("incarcare") or d.poate("review") else None,
        "sesizari": {"noi": numar_noi(db)} if d.poate("sesizari") else None,
        "sali": _sali(db, azi) if d.poate("evenimente") else None,
        "structura": {"termene": termene(db, azi)} if d.poate("structura") else None,
        "calendar": _calendar(db, acum) if d.poate("evenimente") else None,
        "utilizatori": _utilizatori(db) if d.poate("utilizatori") else None,
        "voluntari": _voluntari(db) if d.poate("voluntari") else None,
        "interfata": _interfata(db, azi) if d.poate("interfata") else None,
        "incarcare": _incarcare(db) if d.poate("incarcare") else None,
    }
