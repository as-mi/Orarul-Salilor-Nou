"""4.2 Orarul: ORA și ORA_GRUPA.

ORA.ID_GRUPA e pagina care deține activitatea, nu publicul ei; vizibilitatea se calculează din
ierarhie plus legăturile explicite din ORA_GRUPA. Schema nu presupune o singură activitate pe
slot și nu fixează un interval orar, ca generatorul viitor să poată adăuga tabele lângă ea."""
from __future__ import annotations

from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import FRECVENTE, ZILE

GRUP = "orar"


class Ora(Base):
    __tablename__ = "ORA"
    __table_args__ = (
        check_in("ZI_SAPTAMANA", ZILE, "zi"),
        CheckConstraint('"ORA_INCEPUT" < "ORA_SFARSIT"', name="interval"),
        check_in("FRECVENTA", FRECVENTE, "frecventa", nullable=True),
        Index(None, "ID_GRUPA", "ZI_SAPTAMANA", "ORA_INCEPUT"),
        Index(None, "ID_SALA", "ZI_SAPTAMANA", "ORA_INCEPUT"),
        {"info": {"grup": GRUP}},
    )

    id_ora: Mapped[int] = mapped_column("ID_ORA", Integer, primary_key=True)
    id_profesor: Mapped[int | None] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR"), index=True
    )
    id_materie: Mapped[int | None] = mapped_column(
        "ID_MATERIE", Integer, ForeignKey("MATERIE.ID_MATERIE"), index=True
    )
    id_sala: Mapped[int | None] = mapped_column(
        "ID_SALA", Integer, ForeignKey("SALA.ID_SALA"), index=True
    )
    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA"), nullable=False, index=True
    )
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA"), nullable=False, index=True
    )
    tip_ora_materie: Mapped[str | None] = mapped_column("TIP_ORA_MATERIE", String(24))
    ora_inceput: Mapped[time] = mapped_column("ORA_INCEPUT", Time, nullable=False)
    ora_sfarsit: Mapped[time] = mapped_column("ORA_SFARSIT", Time, nullable=False)
    zi_saptamana: Mapped[str] = mapped_column("ZI_SAPTAMANA", String(12), nullable=False)
    frecventa: Mapped[str | None] = mapped_column("FRECVENTA", String(4))
    #: Textul brut, de exemplu „sapt 1-7”.
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))
    semigrupa: Mapped[str | None] = mapped_column("SEMIGRUPA", String(8))
    #: Diviziunea internă a unui opțional (`seria_1`, `sgr_11`), cum o scrie orarul facultății;
    #: doar de afișat, nu e o semigrupă (nu filtrează orarul grupei).
    sectiune: Mapped[str | None] = mapped_column("SECTIUNE", String(16))
    #: Proveniența rândului: fișierul și linia din CSV.
    sursa_pagina: Mapped[str | None] = mapped_column("SURSA_PAGINA", String(60))


class OraGrupa(Base):
    """Legătura explicită: pachete și activități partajate de mai multe formațiuni."""

    __tablename__ = "ORA_GRUPA"
    __table_args__ = {"info": {"grup": GRUP}}

    id_ora: Mapped[int] = mapped_column(
        "ID_ORA", Integer, ForeignKey("ORA.ID_ORA", ondelete="CASCADE"), primary_key=True
    )
    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), primary_key=True
    )


class OraProfesor(Base):
    """Profesorii în plus ai unei ore („A / B”), cu aceeași semnificație ca ACTIVITATE_PROFESOR:
    cu SAPTAMANI predă doar atunci (titularul restul), fără predă împreună cu titularul."""

    __tablename__ = "ORA_PROFESOR"
    __table_args__ = {"info": {"grup": GRUP}}

    id_ora: Mapped[int] = mapped_column(
        "ID_ORA", Integer, ForeignKey("ORA.ID_ORA", ondelete="CASCADE"), primary_key=True
    )
    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), primary_key=True
    )
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))
