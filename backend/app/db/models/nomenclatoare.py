"""4.1 Nomenclatoare: PROFESOR, SALA, GRUPA, PERIOADA, MATERIE."""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, UniqueConstraint, false, text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import CATEGORII_SALA, FELURI_PROFESOR, NIVELURI, TIPURI_SALA

GRUP = "nomenclatoare"


class Profesor(Base):
    __tablename__ = "PROFESOR"
    __table_args__ = (check_in("FEL", FELURI_PROFESOR, "fel"), {"info": {"grup": GRUP}})

    id_profesor: Mapped[int] = mapped_column("ID_PROFESOR", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(120), nullable=False, unique=True)
    titlu: Mapped[str | None] = mapped_column("TITLU", String(40))
    slug: Mapped[str] = mapped_column("SLUG", String(140), nullable=False, unique=True)
    #: Contul cadrului didactic; NULL = placeholder, fără cont.
    id_user: Mapped[int | None] = mapped_column("ID_USER", Integer, ForeignKey("USER.ID", ondelete="SET NULL"))
    fel: Mapped[str] = mapped_column("FEL", String(10), nullable=False, default="titular", server_default="titular")


class Sala(Base):
    __tablename__ = "SALA"
    __table_args__ = (
        check_in("TIP", TIPURI_SALA, "tip"),
        check_in("CATEGORIE", tuple(CATEGORII_SALA), "categorie", nullable=True),
        {"info": {"grup": GRUP}},
    )

    id_sala: Mapped[int] = mapped_column("ID_SALA", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(80), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column("SLUG", String(90), nullable=False, unique=True)
    tip: Mapped[str] = mapped_column(
        "TIP", String(16), nullable=False, default="fizica", server_default="fizica"
    )
    nr_locuri: Mapped[int | None] = mapped_column("NR_LOCURI", Integer)
    #: Exclusă din căutarea sălilor libere.
    blocata: Mapped[bool] = mapped_column(
        "BLOCATA", Boolean, nullable=False, default=False, server_default=false()
    )
    #: Pentru generator; NULL = dedusă din nume (Amf → amfiteatru, L → laborator, S → seminar).
    categorie: Mapped[str | None] = mapped_column("CATEGORIE", String(24))
    #: Clădirea / corpul, pentru continuitatea spațială.
    corp: Mapped[str | None] = mapped_column("CORP", String(40))


class Grupa(Base):
    """Unitate de învățământ: specializare, serie, grupă, semigrupă sau pachet (optional).
    Arbore cu rădăcini multiple; pachetele nu sunt părintele nimănui."""

    __tablename__ = "GRUPA"
    __table_args__ = (
        UniqueConstraint("SLUG", "AN_UNIVERSITAR"),
        Index(None, "TIP", "AN_UNIVERSITAR"),
        check_in("TIP", NIVELURI, "tip"),
        {"info": {"grup": GRUP}},
    )

    id_grupa: Mapped[int] = mapped_column("ID_GRUPA", Integer, primary_key=True)
    parinte: Mapped[int | None] = mapped_column(
        "PARINTE", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="SET NULL"), index=True
    )
    nume: Mapped[str] = mapped_column("NUME", String(160), nullable=False)
    an_universitar: Mapped[str] = mapped_column("AN_UNIVERSITAR", String(12), nullable=False)
    tip: Mapped[str] = mapped_column(
        "TIP", String(16), nullable=False, default="grupa", server_default="grupa"
    )
    slug: Mapped[str] = mapped_column("SLUG", String(180), nullable=False)
    specializare: Mapped[str | None] = mapped_column("SPECIALIZARE", String(16), index=True)
    an_studiu: Mapped[int | None] = mapped_column("AN_STUDIU", Integer)
    #: Numărul de studenți (la frunzele ierarhiei); NULL = necunoscut.
    nr_studenti: Mapped[int | None] = mapped_column("NR_STUDENTI", Integer)


class Perioada(Base):
    """Containerul unui orar publicat pentru (an universitar, semestru)."""

    __tablename__ = "PERIOADA"
    __table_args__ = (
        UniqueConstraint("SEMESTRU", "AN_UNIV"),
        check_in("SEMESTRU", (1, 2), "semestru"),
        # cel mult o perioadă implicită
        Index(
            "uq_PERIOADA_implicita",
            "IMPLICITA",
            unique=True,
            postgresql_where=text('"IMPLICITA"'),
            sqlite_where=text('"IMPLICITA"'),
        ),
        {"info": {"grup": GRUP}},
    )

    id_perioada: Mapped[int] = mapped_column("ID_PERIOADA", Integer, primary_key=True)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    implicita: Mapped[bool] = mapped_column(
        "IMPLICITA", Boolean, nullable=False, default=False, server_default=false()
    )


class Materie(Base):
    """Disciplina, sub abrevierea din orar. Câmpurile de plan de învățământ sunt opționale."""

    __tablename__ = "MATERIE"
    __table_args__ = {"info": {"grup": GRUP}}

    id_materie: Mapped[int] = mapped_column("ID_MATERIE", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(160), nullable=False)
    slug: Mapped[str] = mapped_column("SLUG", String(180), nullable=False, unique=True)
    denumire: Mapped[str | None] = mapped_column("DENUMIRE", String(200))
    credite: Mapped[int | None] = mapped_column("CREDITE", Integer)
    tip_materie: Mapped[str | None] = mapped_column("TIP_MATERIE", String(40))
    forma_evaluare: Mapped[str | None] = mapped_column("FORMA_EVALUARE", String(40))
    tip_disciplina: Mapped[str | None] = mapped_column("TIP_DISCIPLINA", String(40))
    an: Mapped[int | None] = mapped_column("AN", Integer)
    semestru: Mapped[int | None] = mapped_column("SEMESTRU", Integer)
    nr_ore_c: Mapped[int | None] = mapped_column("NR_ORE_C", Integer)
    nr_ore_s: Mapped[int | None] = mapped_column("NR_ORE_S", Integer)
    nr_ore_l: Mapped[int | None] = mapped_column("NR_ORE_L", Integer)
    nr_ore_p: Mapped[int | None] = mapped_column("NR_ORE_P", Integer)
