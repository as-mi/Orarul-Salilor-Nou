"""4.4 Timpul academic și importul: STRUCTURA_AN, ANCORA_SAPTAMANA, SURSA_ORAR, SETARE.

Trei noțiuni distincte: PERIOADA e containerul orarului, STRUCTURA_AN e calendarul anului,
ANCORA_SAPTAMANA e rezerva pentru numerotarea săptămânilor când structura lipsește."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import FELURI_PERIOADA, FELURI_SURSA, FRECVENTE, PENTRU

GRUP = "timp"


class StructuraAn(Base):
    __tablename__ = "STRUCTURA_AN"
    __table_args__ = (
        check_in("FEL", FELURI_PERIOADA, "fel"),
        check_in("PENTRU", PENTRU, "pentru"),
        CheckConstraint('"DATA_INCEPUT" <= "DATA_SFARSIT"', name="interval"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False, index=True)
    fel: Mapped[str] = mapped_column("FEL", String(10), nullable=False)
    #: NULL pentru perioadele care țin de tot anul.
    semestru: Mapped[int | None] = mapped_column("SEMESTRU", Integer)
    nume: Mapped[str | None] = mapped_column("NUME", String(80))
    data_inceput: Mapped[date] = mapped_column("DATA_INCEPUT", Date, nullable=False)
    data_sfarsit: Mapped[date] = mapped_column("DATA_SFARSIT", Date, nullable=False)
    #: Doar la activitatea didactică: fixează săptămâna fără să avanseze numărătoarea.
    saptamana: Mapped[int | None] = mapped_column("SAPTAMANA", Integer)
    pentru: Mapped[str] = mapped_column(
        "PENTRU", String(12), nullable=False, default="toti", server_default="toti"
    )


class AncoraSaptamana(Base):
    __tablename__ = "ANCORA_SAPTAMANA"
    __table_args__ = (
        UniqueConstraint("AN_UNIV", "SEMESTRU", "INCEPUT"),
        check_in("PARITATE", FRECVENTE, "paritate"),
        {"info": {"grup": GRUP}},
    )

    id_ancora: Mapped[int] = mapped_column("ID_ANCORA", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    #: Normalizat la luni.
    inceput: Mapped[date] = mapped_column("INCEPUT", Date, nullable=False)
    numar: Mapped[int] = mapped_column("NUMAR", Integer, nullable=False)
    paritate: Mapped[str] = mapped_column("PARITATE", String(2), nullable=False)


class SursaOrar(Base):
    """Evidența ultimului import reușit pentru (an, semestru, fel)."""

    __tablename__ = "SURSA_ORAR"
    __table_args__ = (
        UniqueConstraint("AN_UNIV", "SEMESTRU", "FEL"),
        check_in("FEL", FELURI_SURSA, "fel"),
        {"info": {"grup": GRUP}},
    )

    id_sursa: Mapped[int] = mapped_column("ID_SURSA", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    fel: Mapped[str] = mapped_column("FEL", String(12), nullable=False)
    #: Numele fișierului sau amprenta lui.
    url: Mapped[str] = mapped_column("URL", String(255), nullable=False)
    actualizat: Mapped[datetime | None] = mapped_column("ACTUALIZAT", DateTime)
    verificat_la: Mapped[datetime | None] = mapped_column("VERIFICAT_LA", DateTime)
    ingestat_la: Mapped[datetime | None] = mapped_column("INGESTAT_LA", DateTime)


class VersiuneOrar(Base):
    """Fiecare import aplicat unui semestru, cu fișierul CSV exact, ca să poată fi descărcat sau
    reaplicat. Versiunea în vigoare e cea mai nouă a perioadei."""

    __tablename__ = "VERSIUNE_ORAR"
    __table_args__ = (
        UniqueConstraint("ID_PERIOADA", "NUMAR"),
        check_in("FEL", FELURI_SURSA, "fel"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False, index=True
    )
    #: 1, 2, 3… în cadrul perioadei.
    numar: Mapped[int] = mapped_column("NUMAR", Integer, nullable=False)
    fel: Mapped[str] = mapped_column("FEL", String(12), nullable=False)
    #: Numele fișierului încărcat sau adresa citită de pe site.
    sursa: Mapped[str] = mapped_column("SURSA", String(255), nullable=False)
    amprenta: Mapped[str] = mapped_column("AMPRENTA", String(64), nullable=False)
    continut: Mapped[str] = mapped_column("CONTINUT", Text, nullable=False)
    nr_ore: Mapped[int] = mapped_column("NR_ORE", Integer, nullable=False)
    #: Când versiunea e reaplicarea uneia mai vechi: numărul aceleia.
    restaurata_din: Mapped[int | None] = mapped_column("RESTAURATA_DIN", Integer)
    creata_de: Mapped[str | None] = mapped_column("CREATA_DE", String(120))
    creata_la: Mapped[datetime] = mapped_column("CREATA_LA", DateTime, nullable=False)


class Setare(Base):
    """Stare mică cheie-valoare."""

    __tablename__ = "SETARE"
    __table_args__ = {"info": {"grup": GRUP}}

    cheie: Mapped[str] = mapped_column("CHEIE", String(60), primary_key=True)
    valoare: Mapped[str] = mapped_column("VALOARE", Text, nullable=False)
