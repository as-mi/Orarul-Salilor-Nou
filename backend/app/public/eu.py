"""„Orarul meu”: grupa (și semigrupa) salvată pe contul utilizatorului conectat.

Contul (tabelul USER) se creează la intrare sau la prima cerere, după `sub`-ul din cookie-ul
de sesiune (app/conturi.py). Tot aici: cererea rolului de profesor, aprobată din „Utilizatori”.
Grupele sunt per an universitar; când se publică orarul unui an nou, grupa salvată rămâne
cea veche (`invechita`) până o confirmă studentul pe cea propusă sau alege alta."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..conturi import asigura_cont, profesorul_contului
from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import Departament, Grupa, Profesor, User
from ..domain.transfer import propune_transfer
from ..voluntari import isi_alege_departamentul

router = APIRouter(prefix="/api/eu", tags=["orarul meu"])


def cont_curent(request: Request, db: Session = Depends(get_db)) -> User:
    sesiune = utilizator_curent(request)
    if not sesiune or not sesiune.get("sub"):
        raise HTTPException(401, "trebuie să fii conectat")
    return asigura_cont(db, sesiune)


def _profesor(p: Profesor | None) -> dict | None:
    return {"id": p.id_profesor, "nume": p.nume} if p else None


def _cont(db: Session, u: User) -> dict[str, Any]:
    return {
        "id": u.id,
        "rol": u.rol,
        "profesor": _profesor(profesorul_contului(db, u.id)),
        "cerere": _profesor(db.get(Profesor, u.id_profesor_cerut) if u.id_profesor_cerut else None),
    }


@router.get("/cont")
def contul_meu(u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    return _cont(db, u)


@router.get("/profesori")
def cauta_profesori(q: str = "", _u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    """Profesorii dintre care se alege la cererea rolului de profesor (cel mult 20)."""
    q = q.strip()[:80]
    if len(q) < 2:
        return {"profesori": []}
    gasiti = db.scalars(
        select(Profesor).where(func.lower(Profesor.nume).like(f"%{q.lower()}%")).order_by(Profesor.nume).limit(20)
    )
    return {"profesori": [_profesor(p) for p in gasiti]}


class CerereProfesor(BaseModel):
    id_profesor: int


@router.put("/cerere-profesor")
def cere_rolul_de_profesor(
    body: CerereProfesor, u: User = Depends(cont_curent), db: Session = Depends(get_db)
) -> dict:
    """Cere rolul de profesor pentru un profesor din orar; un admin o aprobă sau o respinge."""
    # contează legătura, nu rolul: un cont vechi cu rolul „profesor” dar fără profesor poate cere
    if profesorul_contului(db, u.id) is not None:
        raise HTTPException(409, "contul e deja legat de un profesor")
    p = db.get(Profesor, body.id_profesor)
    if p is None:
        raise HTTPException(404, "profesorul nu există")
    if p.id_user is not None and p.id_user != u.id:
        raise HTTPException(409, f"{p.nume} e deja legat de alt cont")
    u.id_profesor_cerut = p.id_profesor
    db.commit()
    return _cont(db, u)


@router.delete("/cerere-profesor")
def retrage_cererea(u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    u.id_profesor_cerut = None
    db.commit()
    return _cont(db, u)


def _semigrupe(db: Session, g: Grupa) -> list[str]:
    copii = db.scalars(select(Grupa.nume).where(Grupa.parinte == g.id_grupa, Grupa.tip == "semigrupa"))
    return sorted(n.rsplit(" ", 1)[-1] for n in copii)


def _grupa(db: Session, g: Grupa) -> dict[str, Any]:
    return {
        "slug": g.slug, "nume": g.nume, "an_universitar": g.an_universitar,
        "an_studiu": g.an_studiu, "semigrupe": _semigrupe(db, g),
    }


@router.get("/grupa")
def grupa_mea(u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    p = perioada_efectiva(db)
    an_curent = p.an_univ if p else None
    g = db.get(Grupa, u.id_grupa) if u.id_grupa else None
    invechita = g is not None and an_curent is not None and g.an_universitar != an_curent
    propunere = None
    if invechita:
        candidate = list(db.scalars(select(Grupa).where(Grupa.an_universitar == an_curent, Grupa.tip == "grupa")))
        nou = propune_transfer(g, candidate)
        if nou is not None:
            semigr = _semigrupe(db, nou)
            propunere = {
                "slug": nou.slug, "nume": nou.nume, "semigrupe": semigr,
                # semigrupa se păstrează dacă există și în grupa nouă
                "semigrupa": u.semigrupa if u.semigrupa in semigr else None,
            }
    return {
        "grupa": _grupa(db, g) if g else None,
        "semigrupa": u.semigrupa if g else None,
        "an_curent": an_curent,
        "invechita": invechita,
        "propunere": propunere,
    }


class AlegereGrupa(BaseModel):
    slug: str | None = Field(default=None, max_length=180)
    semigrupa: str | None = Field(default=None, max_length=8)


@router.put("/grupa")
def alege_grupa(body: AlegereGrupa, u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    if body.slug is None:
        u.id_grupa, u.semigrupa = None, None
        db.commit()
        return grupa_mea(u, db)
    p = perioada_efectiva(db)
    if p is None:
        raise HTTPException(404, "niciun orar publicat")
    g = db.scalar(select(Grupa).where(Grupa.slug == body.slug, Grupa.an_universitar == p.an_univ, Grupa.tip == "grupa"))
    if g is None:
        raise HTTPException(404, "grupa nu există în anul curent")
    if body.semigrupa and body.semigrupa not in _semigrupe(db, g):
        raise HTTPException(422, f"{g.nume} nu are semigrupa {body.semigrupa}")
    u.id_grupa, u.semigrupa = g.id_grupa, body.semigrupa or None
    db.commit()
    return grupa_mea(u, db)


class AlegereDepartament(BaseModel):
    id_departament: int | None = None


@router.put("/departament")
def alege_departamentul(
    body: AlegereDepartament, request: Request, u: User = Depends(cont_curent), db: Session = Depends(get_db)
) -> dict:
    """Voluntarul își alege departamentul (sau niciunul); CDDD și ceilalți nu au unul."""
    if not isi_alege_departamentul(utilizator_curent(request) or {}, u):
        raise HTTPException(403, "doar voluntarii își aleg departamentul")
    if body.id_departament is not None:
        d = db.get(Departament, body.id_departament)
        if d is None or not d.activ:
            raise HTTPException(422, "departamentul nu există sau nu mai e activ")
    u.id_departament = body.id_departament
    db.commit()
    return {"departament": u.id_departament}
