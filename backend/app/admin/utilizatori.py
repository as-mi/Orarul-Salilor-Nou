"""Panoul „Utilizatori” (permisiunea `utilizatori`): rolul local al fiecărui cont, permisiunile
acordate peste cele din SSO și cererile rolului de profesor.

Gărzi împotriva escaladării:
- rolul „admin” vine doar din SSO;
- nimeni nu-și schimbă propriul rol, propria cerere sau propriile permisiuni;
- cine nu e admin dă sau retrage doar permisiuni pe care le are el însuși, niciodată
  `utilizatori`, și nu atinge conturile protejate (admini și cei care au `utilizatori`)."""
from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..config import load_config
from ..conturi import cont_existent
from ..db.engine import get_db
from ..db.models import PermisiuneModel, Profesor, User
from ..db.vocabular import CHEI_PERMISIUNE
from ..permisiuni import ETICHETE, ROLURI_LOCALE, din_sso, drepturi
from ..sso import ROLURI_ADMIN_EXTRA
from .deps import utilizator_conectat

router = APIRouter(prefix="/utilizatori", tags=["admin: utilizatori"])

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]
CheiePermisiune = Literal[CHEI_PERMISIUNE]  # type: ignore[valid-type]


def _profesor(p: Profesor | None) -> dict | None:
    return {"id": p.id_profesor, "nume": p.nume} if p else None


def _roluri_sso(u: User) -> dict[str, list[str]]:
    try:
        r = json.loads(u.roluri_sso or "{}")
    except ValueError:
        r = {}
    return {"realm": list(r.get("realm") or []), "client": list(r.get("client") or [])}


def descrie_toti(db: Session, conturi: Sequence[User]) -> list[dict]:
    """Conturile, așa cum le arată panoul. Profesorii și permisiunile se încarcă dintr-o dată
    pentru toate conturile (trei interogări, oricâte rânduri)."""
    ids = [u.id for u in conturi]
    if not ids:
        return []
    legati: dict[int, Profesor] = {}
    for p in db.scalars(select(Profesor).where(Profesor.id_user.in_(ids)).order_by(Profesor.nume)):
        legati.setdefault(p.id_user, p)  # type: ignore[arg-type]
    id_cereri = {u.id_profesor_cerut for u in conturi if u.id_profesor_cerut}
    cerute = (
        {p.id_profesor: p for p in db.scalars(select(Profesor).where(Profesor.id_profesor.in_(id_cereri)))}
        if id_cereri
        else {}
    )
    acordate: dict[int, list[str]] = defaultdict(list)
    for uid, cheie in db.execute(
        select(PermisiuneModel.id_user, PermisiuneModel.cheie).where(PermisiuneModel.id_user.in_(ids))
    ):
        acordate[uid].append(cheie)

    roluri_admin = (load_config().rol_admin, *ROLURI_ADMIN_EXTRA)
    rez = []
    for u in conturi:
        roluri = _roluri_sso(u)
        rez.append(
            {
                "id": u.id,
                "nume": u.nume,
                "email": u.email,
                "rol": u.rol,
                "profesor": _profesor(legati.get(u.id)),
                "cerere": _profesor(cerute.get(u.id_profesor_cerut)) if u.id_profesor_cerut else None,
                "e_admin": any(r in roluri["realm"] for r in roluri_admin),
                "roluri_sso": roluri,
                "din_sso": sorted(din_sso(roluri["realm"], roluri["client"])),
                "acordate": sorted(acordate[u.id]),
            }
        )
    return rez


def descrie(db: Session, u: User) -> dict:
    return descrie_toti(db, [u])[0]


def _cont(db: Session, uid: int) -> User:
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "contul nu există")
    return u


def _poate_modifica(db: Session, sesiune: dict[str, Any], u: User) -> None:
    """Gărzile comune tuturor modificărilor unui cont."""
    eu = cont_existent(db, sesiune)
    if eu is not None and eu.id == u.id:
        raise HTTPException(403, "contul propriu îl modifică alt cont")
    if sesiune.get("e_admin"):
        return
    d = descrie(db, u)
    if d["e_admin"] or "utilizatori" in d["din_sso"] or "utilizatori" in d["acordate"]:
        raise HTTPException(403, "conturile adminilor și ale celor care gestionează utilizatori le modifică doar adminii")


def _leaga_profesor(db: Session, u: User, id_profesor: int) -> None:
    """Face din `u` contul profesorului: îl dezleagă de alți profesori, apoi îl leagă."""
    p = db.get(Profesor, id_profesor)
    if p is None:
        raise HTTPException(404, "profesorul nu există")
    if p.id_user is not None and p.id_user != u.id:
        raise HTTPException(409, f"{p.nume} e deja legat de alt cont")
    db.execute(
        update(Profesor)
        .where(Profesor.id_user == u.id, Profesor.id_profesor != p.id_profesor)
        .values(id_user=None)
    )
    p.id_user = u.id
    u.rol = "profesor"
    u.id_profesor_cerut = None


def _tipar(text: str) -> str:
    """Tiparul LIKE pentru o căutare: `%` și `_` din text se caută ca atare."""
    curat = text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{curat}%"


@router.get("")
def lista(
    sesiune: Sesiune,
    db: Session = Depends(get_db),
    q: str = Query(default="", max_length=120),
) -> dict:
    cerere = select(User)
    if q.strip():
        t = _tipar(q.strip())
        cerere = cerere.where(
            or_(func.lower(User.nume).like(t, escape="\\"), func.lower(User.email).like(t, escape="\\"))
        )
    cerere = cerere.order_by(func.lower(User.nume)).limit(500)
    # cererile în așteptare se arată mereu, indiferent de căutare
    cereri = db.scalars(select(User).where(User.id_profesor_cerut.is_not(None)).order_by(func.lower(User.nume)))
    eu = cont_existent(db, sesiune)
    return {
        "utilizatori": descrie_toti(db, list(db.scalars(cerere))),
        "cereri": descrie_toti(db, list(cereri)),
        "chei": [{"cheie": c, "eticheta": ETICHETE[c]} for c in CHEI_PERMISIUNE],
        "roluri": list(ROLURI_LOCALE),
        "eu": eu.id if eu else None,
        # ce poate bifa contul curent: adminii tot, ceilalți doar ce au, fără „utilizatori”
        "poate_da": sorted(
            CHEI_PERMISIUNE if sesiune.get("e_admin") else drepturi(db, sesiune).permisiuni - {"utilizatori"}
        ),
    }


class RolIn(BaseModel):
    rol: Literal["student", "voluntar", "profesor"]
    id_profesor: int | None = None


@router.put("/{uid}/rol")
def schimba_rolul(uid: int, body: RolIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    """Rolul local al unui cont. Pentru „profesor” trebuie ales și profesorul: al cui orar e
    al contului. Decizia unui admin închide și cererea în așteptare, dacă era una."""
    u = _cont(db, uid)
    _poate_modifica(db, sesiune, u)
    if body.rol == "profesor":
        if body.id_profesor is None:
            raise HTTPException(422, f"pentru rolul de profesor, alege profesorul lui {u.nume}")
        _leaga_profesor(db, u, body.id_profesor)
    else:
        db.execute(update(Profesor).where(Profesor.id_user == u.id).values(id_user=None))
        u.rol = body.rol
        u.id_profesor_cerut = None
    db.commit()
    return descrie(db, u)


class CerereIn(BaseModel):
    actiune: Literal["aproba", "respinge"]


@router.post("/{uid}/cerere")
def trateaza_cererea(uid: int, body: CerereIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    u = _cont(db, uid)
    _poate_modifica(db, sesiune, u)
    if u.id_profesor_cerut is None:
        raise HTTPException(409, "contul nu are o cerere în așteptare")
    if body.actiune == "aproba":
        _leaga_profesor(db, u, u.id_profesor_cerut)
    else:
        u.id_profesor_cerut = None
    db.commit()
    return descrie(db, u)


class PermisiuniIn(BaseModel):
    chei: list[CheiePermisiune] = Field(default_factory=list, max_length=len(CHEI_PERMISIUNE))


@router.put("/{uid}/permisiuni")
def salveaza_permisiunile(uid: int, body: PermisiuniIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    """Permisiunile acordate în Orar. Ce vine din SSO rămâne: aici doar se adaugă peste el."""
    u = _cont(db, uid)
    _poate_modifica(db, sesiune, u)
    existente = {p.cheie: p for p in db.scalars(select(PermisiuneModel).where(PermisiuneModel.id_user == u.id))}
    dorite = set(body.chei)
    schimbate = (dorite - set(existente)) | (set(existente) - dorite)
    if not sesiune.get("e_admin"):
        if "utilizatori" in schimbate:
            raise HTTPException(403, "permisiunea „utilizatori” o dau sau o retrag doar adminii")
        straine = schimbate - drepturi(db, sesiune).permisiuni
        if straine:
            raise HTTPException(403, f"poți da sau retrage doar permisiuni pe care le ai: {', '.join(sorted(straine))}")
    autor = (sesiune.get("nume") or sesiune.get("email") or "admin")[:120]
    for cheie in sorted(dorite - set(existente)):
        db.add(PermisiuneModel(id_user=u.id, cheie=cheie, acordat_de=autor, acordat_la=datetime.now()))
    for cheie in set(existente) - dorite:
        db.delete(existente[cheie])
    db.commit()
    return descrie(db, u)
