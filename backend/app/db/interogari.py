"""Interogări folosite de mai multe acțiuni de admin (și, mai târziu, de paginile publice)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..domain.saptamani import AncoraSaptamana as Ancora
from ..domain.saptamani import CalendarAcademic, PerioadaAn
from .models import AncoraSaptamana, Ora, Perioada, StructuraAn


def perioade_cu_ore(db: Session) -> list[tuple[Perioada, int]]:
    numar = (
        select(Ora.id_perioada.label("id_p"), func.count().label("n")).group_by(Ora.id_perioada).subquery()
    )
    rows = db.execute(
        select(Perioada, func.coalesce(numar.c.n, 0))
        .outerjoin(numar, numar.c.id_p == Perioada.id_perioada)
        .order_by(Perioada.an_univ.desc(), Perioada.semestru.desc())
    ).all()
    return [(p, int(n)) for p, n in rows]


def perioada_efectiva(db: Session) -> Perioada | None:
    """Perioada implicită; fără una marcată, cea mai recentă (an, semestru) care are ore."""
    lista = perioade_cu_ore(db)
    return next((p for p, _ in lista if p.implicita), None) or next(
        (p for p, n in lista if n > 0), None
    )


def perioade_an(db: Session, an: str) -> list[StructuraAn]:
    return list(
        db.scalars(
            select(StructuraAn)
            .where(StructuraAn.an_univ == an)
            .order_by(StructuraAn.data_inceput, StructuraAn.id)
        )
    )


def ca_perioade(randuri: list[StructuraAn]) -> list[PerioadaAn]:
    return [
        PerioadaAn(
            fel=r.fel,
            inceput=r.data_inceput,
            sfarsit=r.data_sfarsit,
            semestru=r.semestru,
            nume=r.nume or "",
            saptamana=r.saptamana,
            an=r.an_univ,
            pentru=r.pentru,
        )
        for r in randuri
    ]


def calendar_academic(db: Session) -> CalendarAcademic:
    """Calendarul din toată structura configurată, cu ancorele ca rezervă."""
    structura = list(db.scalars(select(StructuraAn)))
    ancore = [Ancora(a.inceput, a.numar) for a in db.scalars(select(AncoraSaptamana))]
    return CalendarAcademic(perioade=ca_perioade(structura), ancore=ancore)
