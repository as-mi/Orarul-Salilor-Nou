"""„Tutoriatele mele” (#35): tutorii își văd tutoriatele semestrului, cu programul și următoarea
ședință, și își editează linkurile și descrierea (`cere_tutor`: doar ale lor)."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import calendar_academic, perioada_efectiva
from ..db.models import Sala, Tutor, Tutoriat, TutoriatAnunt, TutoriatExceptie, User
from ..db.vocabular import ZILE
from ..domain.sedinte_tutoriat import ExceptieSedinta, sedinte, urmatoarea
from . import schema as s
from .deps import cere_tutor, cont_conectat
from .publice import descrie_anunt, descrie_exceptie, descrie_tutoriat

router = APIRouter()

WHATSAPP = re.compile(r"^https://chat\.whatsapp\.com/[A-Za-z0-9]{8,64}$")
GITHUB = re.compile(r"^https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:/[A-Za-z0-9._-]{1,100}){0,4}/?$")


def zile_semestrului(db: Session, t: Tutoriat) -> list[date]:
    """Zilele didactice ale semestrului tutoriatului; fără structura anului, următoarele 14 zile."""
    from ..public.export import zile_didactice  # export importă orarul, care importă tutoriatele

    zile = [z for z, _ in zile_didactice(calendar_academic(db), t.an_univ, t.semestru)]
    return zile or [date.today() + timedelta(days=i) for i in range(14)]


def exceptii_sedinte(db: Session, id_tutoriat: int) -> list[ExceptieSedinta]:
    rez = []
    for e in db.scalars(select(TutoriatExceptie).where(TutoriatExceptie.id_tutoriat == id_tutoriat)):
        sala = db.get(Sala, e.id_sala_noua) if e.id_sala_noua else None
        rez.append(ExceptieSedinta(e.data, e.fel, e.data_noua, e.ora_inceput_noua, e.ora_sfarsit_noua, sala.nume if sala else None))
    return rez


def sedintele(db: Session, t: Tutoriat):  # noqa: ANN201
    sala = db.get(Sala, t.id_sala) if t.id_sala else None
    return sedinte(zile_semestrului(db, t), ZILE.index(t.zi_saptamana), t.ora_inceput, t.ora_sfarsit,
                   sala.nume if sala else None, exceptii_sedinte(db, t.id_tutoriat))


def descrie_al_meu(db: Session, t: Tutoriat, acum: datetime | None = None) -> s.TutoriatMeu:
    urm = urmatoarea(sedintele(db, t), acum or datetime.now())
    anunturi = db.scalars(select(TutoriatAnunt).where(TutoriatAnunt.id_tutoriat == t.id_tutoriat)
                          .order_by(TutoriatAnunt.creat_la.desc(), TutoriatAnunt.id.desc()))
    exceptii = db.scalars(select(TutoriatExceptie).where(TutoriatExceptie.id_tutoriat == t.id_tutoriat)
                          .order_by(TutoriatExceptie.data))
    return s.TutoriatMeu(
        **descrie_tutoriat(db, t).model_dump(),
        urmatoarea_sedinta=datetime.combine(urm.data, urm.inceput) if urm else None,
        anunturi=[descrie_anunt(db, a) for a in anunturi], toate_exceptiile=[descrie_exceptie(db, e) for e in exceptii],
    )


def tutoriatele_tinute(db: Session, u: User) -> list[Tutoriat]:
    """Tutoriatele semestrului afișat pe care le ține userul."""
    p = perioada_efectiva(db)
    if p is None:
        return []
    return list(db.scalars(
        select(Tutoriat).join(Tutor, Tutor.id_tutoriat == Tutoriat.id_tutoriat)
        .where(Tutor.id_user == u.id, Tutoriat.an_univ == p.an_univ, Tutoriat.semestru == p.semestru)
        .order_by(Tutoriat.materie, Tutoriat.zi_saptamana, Tutoriat.ora_inceput)
    ))


@router.get("/mele", response_model=s.TutoriateleMele)
def tutoriatele_mele(u: User = Depends(cont_conectat), db: Session = Depends(get_db)) -> s.TutoriateleMele:
    return s.TutoriateleMele(tutoriate=[descrie_al_meu(db, t) for t in tutoriatele_tinute(db, u)])


def _link(valoare: str | None, model: re.Pattern, exemplu: str) -> str | None:
    v = (valoare or "").strip()
    if not v:
        return None
    if not model.match(v):
        raise HTTPException(422, f"linkul trebuie să fie de forma {exemplu}")
    return v


@router.put("/{id_tutoriat}", response_model=s.TutoriatMeu, dependencies=[Depends(cere_tutor)])
def modifica_tutoriatul(id_tutoriat: int, body: s.TutoriatModificare, db: Session = Depends(get_db)) -> s.TutoriatMeu:
    t = db.get(Tutoriat, id_tutoriat)
    campuri = body.model_fields_set
    if "link_whatsapp" in campuri:
        t.link_whatsapp = _link(body.link_whatsapp, WHATSAPP, "https://chat.whatsapp.com/…")
    if "link_github" in campuri:
        t.link_github = _link(body.link_github, GITHUB, "https://github.com/…")
    if "descriere" in campuri:
        t.descriere = (body.descriere or "").strip() or None
    db.commit()
    return descrie_al_meu(db, t)
