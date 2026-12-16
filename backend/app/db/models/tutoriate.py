"""Tutoriatele: ședințe săptămânale pe serii, ținute de studenți din anii mari.

Vin din „Orarul tutoriatelor” publicat de FMI, citit odată cu orarul grupelor și trecut prin
aceeași coadă de verificare. Nu sunt ore din orar (nu au profesor, nu intră în ORA), dar ocupă
săli: apar pe orarul sălii și contează la sălile libere. Studenții le văd pe orarul grupei din
seriile vizate, ascunse implicit (fiecare bifează ce tutoriate vrea să vadă).
"""
from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import ZILE

GRUP = "tutoriate"


class Tutoriat(Base):
    __tablename__ = "TUTORIAT"
    __table_args__ = (
        check_in("ZI_SAPTAMANA", ZILE, "zi"),
        Index(None, "AN_UNIV", "SEMESTRU"),
        {"info": {"grup": GRUP}},
    )

    id_tutoriat: Mapped[int] = mapped_column("ID_TUTORIAT", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    materie: Mapped[str] = mapped_column("MATERIE", String(160), nullable=False)
    zi_saptamana: Mapped[str] = mapped_column("ZI_SAPTAMANA", String(10), nullable=False)
    ora_inceput: Mapped[time] = mapped_column("ORA_INCEPUT", Time, nullable=False)
    ora_sfarsit: Mapped[time] = mapped_column("ORA_SFARSIT", Time, nullable=False)
    id_sala: Mapped[int | None] = mapped_column(
        "ID_SALA", Integer, ForeignKey("SALA.ID_SALA", ondelete="SET NULL"), index=True
    )
    #: Codul specializării, ca la GRUPA.SPECIALIZARE (INFO, MATE, CTI, …).
    specializare: Mapped[str] = mapped_column("SPECIALIZARE", String(16), nullable=False)
    #: Numerele seriilor vizate, separate prin virgulă: „13,14,15”.
    serii: Mapped[str] = mapped_column("SERII", String(80), nullable=False)
    #: Citirea din care vine; NULL = făcut altfel. „Aplică” înlocuiește doar tutoriatele
    #: semestrului venite dintr-o citire.
    id_citire: Mapped[int | None] = mapped_column(
        "ID_CITIRE", Integer, ForeignKey("CITIRE_WEB.ID_CITIRE", ondelete="SET NULL")
    )
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
