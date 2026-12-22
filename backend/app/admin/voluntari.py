"""Panoul „Voluntari” (permisiunea `voluntari`; CDDD, adică adminii, o au implicit): departamentul
fiecărui voluntar, trainingurile făcute la alte departamente și rolurile din Orar.

Voluntar = contul cu rolul local „voluntar”, sau cu un departament ori un training trecut.
Rolurile (permisiunile) se dau cu aceleași gărzi ca în „Utilizatori”: cine nu e admin dă doar
ce are el, niciodată `utilizatori`, și nu atinge conturile protejate."""
from __future__ import annotations

from collections import defaultdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..conturi import cont_existent
from ..db.engine import get_db
from ..db.models import Departament, User, VoluntarTraining
from ..db.vocabular import CHEI_PERMISIUNE
from ..permisiuni import ETICHETE, drepturi
from .deps import utilizator_conectat
from .utilizatori import PermisiuniIn, _tipar, descrie_toti, salveaza_permisiunile

router = APIRouter(prefix="/voluntari", tags=["admin: voluntari"])

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]

PE_PAGINA = 25


def e_voluntar():
    """Condiția SQL „e voluntar”: rolul local, un departament sau măcar un training."""
    are_training = select(VoluntarTraining.id_user).where(VoluntarTraining.id_user == User.id).exists()
    return or_(User.rol == "voluntar", User.id_departament.is_not(None), are_training)


def descrie(db: Session, conturi: list[User]) -> list[dict]:
    """Ca în „Utilizatori” (rolurile SSO și permisiunile), plus departamentul și trainingurile."""
    tr: dict[int, list[int]] = defaultdict(list)
    ids = [u.id for u in conturi]
    if ids:
        for uid, did in db.execute(
            select(VoluntarTraining.id_user, VoluntarTraining.id_departament).where(VoluntarTraining.id_user.in_(ids))
        ):
            tr[uid].append(did)
    return [
        {
            "id": d["id"], "nume": d["nume"], "email": d["email"], "rol": d["rol"], "e_admin": d["e_admin"],
            "din_sso": d["din_sso"], "acordate": d["acordate"],
            "departament": u.id_departament, "traininguri": sorted(tr[u.id]),
        }
        for u, d in zip(conturi, descrie_toti(db, conturi), strict=True)
    ]


def _cont(db: Session, uid: int) -> User:
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "contul nu există")
    return u


@router.get("")
def lista(
    sesiune: Sesiune,
    db: Session = Depends(get_db),
    q: str = Query(default="", max_length=120),
    departament: str = Query(default="", max_length=12, description="id-ul unui departament sau „fara”"),
    training: int | None = None,
    pagina: int = Query(default=1, ge=1, le=10_000),
) -> dict:
    """Voluntarii, filtrați și pe pagini, plus câți are fiecare departament (pentru filtre)."""
    cond = [e_voluntar()]
    if q.strip():
        t = _tipar(q.strip())
        cond.append(or_(func.lower(User.nume).like(t, escape="\\"), func.lower(User.email).like(t, escape="\\")))
    if training is not None:
        cond.append(
            select(VoluntarTraining.id_user)
            .where(VoluntarTraining.id_user == User.id, VoluntarTraining.id_departament == training)
            .exists()
        )
    # numărătorile pe departamente țin cont de căutare și de training, nu și de filtrul pe departament
    pe_dep = {
        (str(did) if did is not None else "fara"): n
        for did, n in db.execute(select(User.id_departament, func.count()).where(*cond).group_by(User.id_departament))
    }
    if departament == "fara":
        cond.append(User.id_departament.is_(None))
    elif departament:
        if not departament.isdigit():
            raise HTTPException(422, "departament: un id sau „fara”")
        cond.append(User.id_departament == int(departament))

    total = db.scalar(select(func.count()).select_from(User).where(*cond)) or 0
    pagini = max(1, -(-total // PE_PAGINA))
    pagina = min(pagina, pagini)
    conturi = list(db.scalars(
        select(User).where(*cond).order_by(func.lower(User.nume), User.id).offset((pagina - 1) * PE_PAGINA).limit(PE_PAGINA)
    ))
    eu = cont_existent(db, sesiune)
    return {
        "voluntari": descrie(db, conturi),
        "total": total,
        "pagina": pagina,
        "pagini": pagini,
        "pe_departament": pe_dep,
        "toti": sum(pe_dep.values()),
        "chei": [{"cheie": c, "eticheta": ETICHETE[c]} for c in CHEI_PERMISIUNE],
        "eu": eu.id if eu else None,
        # ca în „Utilizatori”: adminii tot, ceilalți doar ce au, fără „utilizatori”
        "poate_da": sorted(
            CHEI_PERMISIUNE if sesiune.get("e_admin") else drepturi(db, sesiune).permisiuni - {"utilizatori"}
        ),
    }


class DepartamentIn(BaseModel):
    id_departament: int | None


@router.put("/{uid}/departament")
def schimba_departamentul(uid: int, body: DepartamentIn, db: Session = Depends(get_db)) -> dict:
    """Departamentul unui voluntar (null = niciunul). Trainingul la noul lui departament dispare:
    acum e membru."""
    u = _cont(db, uid)
    if body.id_departament is not None:
        if db.get(Departament, body.id_departament) is None:
            raise HTTPException(422, "departamentul nu există")
        db.execute(delete(VoluntarTraining).where(
            VoluntarTraining.id_user == u.id, VoluntarTraining.id_departament == body.id_departament
        ))
    u.id_departament = body.id_departament
    db.commit()
    return descrie(db, [u])[0]


class TraininguriIn(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=50)


@router.put("/{uid}/traininguri")
def salveaza_trainingurile(uid: int, body: TraininguriIn, db: Session = Depends(get_db)) -> dict:
    """Departamentele la care voluntarul a făcut trainingul (fără al lui: acolo e membru)."""
    u = _cont(db, uid)
    dorite = set(body.ids) - {u.id_departament}
    existente = set(db.scalars(select(Departament.id).where(Departament.id.in_(dorite)))) if dorite else set()
    if lipsa := dorite - existente:
        raise HTTPException(422, f"departamente inexistente: {', '.join(map(str, sorted(lipsa)))}")
    db.execute(delete(VoluntarTraining).where(VoluntarTraining.id_user == u.id))
    db.add_all(VoluntarTraining(id_user=u.id, id_departament=did) for did in sorted(dorite))
    db.commit()
    return descrie(db, [u])[0]


@router.put("/{uid}/permisiuni")
def salveaza_rolurile(uid: int, body: PermisiuniIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    """Rolurile din Orar (de ex. responsabil de tutoriate), cu gărzile din „Utilizatori”."""
    salveaza_permisiunile(uid, body, sesiune, db)
    return descrie(db, [_cont(db, uid)])[0]
