"""Anularea sau mutarea punctuală a unei ședințe (#36), de către tutorii tutoriatului sau un
responsabil. Se văd pe pagina publică, în „Orarul meu” și în exportul în calendar."""
from __future__ import annotations

from datetime import date, datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import Sala, Tutoriat, TutoriatExceptie, User
from ..db.vocabular import ZILE
from . import schema as s
from .deps import cere_tutor
from .publice import descrie_exceptie

router = APIRouter()


def _ora(text: str | None, camp: str) -> time:
    if not text:
        raise HTTPException(422, f"lipsește {camp}")
    h, m = (int(x) for x in text.split(":"))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise HTTPException(422, f"{camp} nu e o oră validă")
    return time(h, m)


def valideaza(t: Tutoriat, body: s.ExceptieNoua, acum: datetime) -> tuple[time | None, time | None]:
    """Ședința există în ziua aceea și nu a trecut; o mutare are ziua și orele noi, în viitor."""
    if body.data.weekday() != ZILE.index(t.zi_saptamana):
        raise HTTPException(422, f"tutoriatul se ține {t.zi_saptamana}; data aleasă e altă zi")
    if datetime.combine(body.data, t.ora_sfarsit) <= acum:
        raise HTTPException(422, "ședința a trecut deja; nu se mai poate anula sau muta")
    if body.fel == "anulat":
        return None, None
    if body.data_noua is None:
        raise HTTPException(422, "lipsește data nouă")
    inceput, sfarsit = _ora(body.inceput_nou, "ora de început"), _ora(body.sfarsit_nou, "ora de sfârșit")
    if sfarsit <= inceput:
        raise HTTPException(422, "ora de sfârșit trebuie să fie după cea de început")
    if datetime.combine(body.data_noua, inceput) <= acum:
        raise HTTPException(422, "noua ședință trebuie să fie în viitor")
    return inceput, sfarsit


def sala_aleasa(db: Session, body: s.ExceptieNoua) -> int | None:
    if body.sala_slug:
        sala = db.scalar(select(Sala).where(Sala.slug == body.sala_slug))
    elif body.id_sala_noua is not None:
        sala = db.get(Sala, body.id_sala_noua)
    else:
        return None
    if sala is None:
        raise HTTPException(422, "sala nu există")
    return sala.id_sala


@router.post("/{id_tutoriat}/exceptii", response_model=s.Exceptie)
def adauga_exceptie(
    id_tutoriat: int, body: s.ExceptieNoua, u: User = Depends(cere_tutor), db: Session = Depends(get_db),
) -> s.Exceptie:
    t = db.get(Tutoriat, id_tutoriat)
    if not body.motiv.strip():
        raise HTTPException(422, "scrie motivul schimbării")
    inceput, sfarsit = valideaza(t, body, datetime.now())
    id_sala = sala_aleasa(db, body)
    exista = db.scalar(select(TutoriatExceptie).where(TutoriatExceptie.id_tutoriat == id_tutoriat, TutoriatExceptie.data == body.data))
    if exista is not None:
        raise HTTPException(409, "ședința din ziua aceea e deja anulată sau mutată; șterge întâi schimbarea")
    e = TutoriatExceptie(
        id_tutoriat=id_tutoriat, data=body.data, fel=body.fel, motiv=body.motiv.strip(), creat_de=u.id, creat_la=datetime.now(),
        data_noua=body.data_noua if body.fel == "mutat" else None, ora_inceput_noua=inceput, ora_sfarsit_noua=sfarsit,
        id_sala_noua=id_sala if body.fel == "mutat" else None,
    )
    db.add(e)
    db.commit()
    return descrie_exceptie(db, e)


@router.delete("/{id_tutoriat}/exceptii/{id_exceptie}", dependencies=[Depends(cere_tutor)])
def sterge_exceptie(id_tutoriat: int, id_exceptie: int, db: Session = Depends(get_db)) -> dict:
    e = db.get(TutoriatExceptie, id_exceptie)
    if e is None or e.id_tutoriat != id_tutoriat:
        raise HTTPException(404, "schimbarea nu există")
    if e.data < date.today():
        raise HTTPException(422, "schimbarea unei ședințe trecute nu se mai poate șterge")
    db.delete(e)
    db.commit()
    return {"ok": True}
