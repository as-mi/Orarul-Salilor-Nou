"""Generatorul de orare: cerințele (ACTIVITATE), configurarea pachetelor, disponibilitatea
profesorilor, rulările și variantele produse.

Orarul public (ORA, ORA_GRUPA) nu e atins de generator decât la publicarea unei variante."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, false,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import (
    CATEGORII_SALA, FELURI_RULARE, FRECVENTE, NIVELURI_PLAN, ORA_MAX, ORA_MIN, STARI_DISPONIBILITATE,
    STARI_RULARE, SURSE_DISPONIBILITATE, SURSE_VARIANTA, TIPARE, TIPURI_PLAN, ZILE,
)

GRUP = "generator"


class Activitate(Base):
    """O cerință: o activitate care trebuie ținută săptămânal (sau o dată la două săptămâni)."""

    __tablename__ = "ACTIVITATE"
    __table_args__ = (
        CheckConstraint('"DURATA" BETWEEN 1 AND 6', name="durata"),
        check_in("TIPAR", TIPARE, "tipar"),
        check_in("CATEGORIE_SALA", tuple(CATEGORII_SALA), "categorie", nullable=True),
        {"info": {"grup": GRUP}},
    )

    id_activitate: Mapped[int] = mapped_column("ID_ACTIVITATE", Integer, primary_key=True)
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False, index=True
    )
    id_materie: Mapped[int | None] = mapped_column("ID_MATERIE", Integer, ForeignKey("MATERIE.ID_MATERIE"))
    tip: Mapped[str | None] = mapped_column("TIP", String(24))
    durata: Mapped[int] = mapped_column("DURATA", Integer, nullable=False)
    tipar: Mapped[str] = mapped_column("TIPAR", String(14), nullable=False, default="saptamanal")
    #: Intervalul de săptămâni, ca în orar („sapt 1-7”); NULL = tot semestrul.
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))
    #: Formațiunea care ține activitatea (grupă, serie, semigrupă sau pachet).
    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), nullable=False
    )
    semigrupa: Mapped[str | None] = mapped_column("SEMIGRUPA", String(8))
    id_profesor: Mapped[int | None] = mapped_column("ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR"))
    categorie_sala: Mapped[str | None] = mapped_column("CATEGORIE_SALA", String(24))
    id_sala_fixa: Mapped[int | None] = mapped_column("ID_SALA_FIXA", Integer, ForeignKey("SALA.ID_SALA"))
    #: NULL = suma studenților formațiunii.
    nr_studenti: Mapped[int | None] = mapped_column("NR_STUDENTI", Integer)
    #: Proveniența: ora din orarul publicat din care a fost preluată.
    id_ora_sursa: Mapped[int | None] = mapped_column("ID_ORA_SURSA", Integer)
    #: Linia din plan din care a fost desfăcută; NULL = preluată din orar sau adăugată direct.
    id_cerinta: Mapped[int | None] = mapped_column(
        "ID_CERINTA", Integer, ForeignKey("CERINTA_PLAN.ID", ondelete="CASCADE"), index=True
    )
    #: Profesorul ales de mână: repartizarea automată nu îl schimbă.
    profesor_fixat: Mapped[bool] = mapped_column(
        "PROFESOR_FIXAT", Boolean, nullable=False, default=False, server_default=false()
    )


class CerintaPlan(Base):
    """O linie din planul perioadei: o componentă a unei discipline la o formațiune, de exemplu
    cursul de POO la seria 14 (nivel formatiune) sau laboratorul de POO la fiecare grupă a seriei
    (nivel grupa), cu un profesor fix sau cu o echipă din care se repartizează automat."""

    __tablename__ = "CERINTA_PLAN"
    __table_args__ = (
        CheckConstraint('"DURATA" BETWEEN 1 AND 6', name="durata"),
        check_in("TIP", TIPURI_PLAN, "tip"),
        check_in("NIVEL", NIVELURI_PLAN, "nivel"),
        check_in("TIPAR", TIPARE, "tipar"),
        check_in("CATEGORIE_SALA", tuple(CATEGORII_SALA), "categorie", nullable=True),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False, index=True
    )
    id_materie: Mapped[int] = mapped_column("ID_MATERIE", Integer, ForeignKey("MATERIE.ID_MATERIE"), nullable=False)
    id_formatiune: Mapped[int] = mapped_column(
        "ID_FORMATIUNE", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), nullable=False, index=True
    )
    tip: Mapped[str] = mapped_column("TIP", String(24), nullable=False)
    nivel: Mapped[str] = mapped_column("NIVEL", String(12), nullable=False, default="formatiune")
    durata: Mapped[int] = mapped_column("DURATA", Integer, nullable=False, default=2)
    tipar: Mapped[str] = mapped_column("TIPAR", String(14), nullable=False, default="saptamanal")
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))
    categorie_sala: Mapped[str | None] = mapped_column("CATEGORIE_SALA", String(24))
    id_sala_fixa: Mapped[int | None] = mapped_column("ID_SALA_FIXA", Integer, ForeignKey("SALA.ID_SALA"))
    #: Titularul: ține toate activitățile liniei. NULL = se repartizează din echipă.
    id_profesor: Mapped[int | None] = mapped_column("ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR"))


class CerintaGrupa(Base):
    """Formațiunile care mai participă la o linie (ca ACTIVITATE_GRUPA): un curs comun mai multor
    serii sau țintele unui pachet de opționale."""

    __tablename__ = "CERINTA_GRUPA"
    __table_args__ = {"info": {"grup": GRUP}}

    id_cerinta: Mapped[int] = mapped_column(
        "ID_CERINTA", Integer, ForeignKey("CERINTA_PLAN.ID", ondelete="CASCADE"), primary_key=True
    )
    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), primary_key=True
    )


class CerintaProfesor(Base):
    """Echipa unei linii din plan: profesorii între care se împart activitățile."""

    __tablename__ = "CERINTA_PROFESOR"
    __table_args__ = (CheckConstraint('"MAX_ORE" IS NULL OR "MAX_ORE" >= 1', name="max_ore"), {"info": {"grup": GRUP}})

    id_cerinta: Mapped[int] = mapped_column(
        "ID_CERINTA", Integer, ForeignKey("CERINTA_PLAN.ID", ondelete="CASCADE"), primary_key=True
    )
    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), primary_key=True
    )
    #: Câte ore pe săptămână ține cel mult din linia aceasta; NULL = fără limită.
    max_ore: Mapped[int | None] = mapped_column("MAX_ORE", Integer)


class CerintaCoprofesor(Base):
    """Profesorii în plus ai unei linii cu titular, copiați pe activitățile ei (vezi
    ACTIVITATE_PROFESOR)."""

    __tablename__ = "CERINTA_COPROFESOR"
    __table_args__ = {"info": {"grup": GRUP}}

    id_cerinta: Mapped[int] = mapped_column(
        "ID_CERINTA", Integer, ForeignKey("CERINTA_PLAN.ID", ondelete="CASCADE"), primary_key=True
    )
    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), primary_key=True
    )
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))


class ActivitateProfesor(Base):
    """Profesorii în plus ai unei activități („A / B”). Cu SAPTAMANI („sapt 8-14”) predă doar
    atunci, iar titularul (ACTIVITATE.ID_PROFESOR) predă restul săptămânilor; fără SAPTAMANI
    predă împreună cu titularul, deci sunt ocupați amândoi."""

    __tablename__ = "ACTIVITATE_PROFESOR"
    __table_args__ = {"info": {"grup": GRUP}}

    id_activitate: Mapped[int] = mapped_column(
        "ID_ACTIVITATE", Integer, ForeignKey("ACTIVITATE.ID_ACTIVITATE", ondelete="CASCADE"), primary_key=True
    )
    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), primary_key=True
    )
    saptamani: Mapped[str | None] = mapped_column("SAPTAMANI", String(80))


class ActivitateGrupa(Base):
    """Formațiuni în plus care participă (ținte de pachet, activități partajate)."""

    __tablename__ = "ACTIVITATE_GRUPA"
    __table_args__ = {"info": {"grup": GRUP}}

    id_activitate: Mapped[int] = mapped_column(
        "ID_ACTIVITATE", Integer, ForeignKey("ACTIVITATE.ID_ACTIVITATE", ondelete="CASCADE"), primary_key=True
    )
    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), primary_key=True
    )


class PachetConfig(Base):
    """Câte opționale alege un student din pachet: 1 = cursurile pot sta în paralel."""

    __tablename__ = "PACHET_CONFIG"
    __table_args__ = (CheckConstraint('"ALEGERI" >= 1', name="alegeri"), {"info": {"grup": GRUP}})

    id_grupa: Mapped[int] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="CASCADE"), primary_key=True
    )
    alegeri: Mapped[int] = mapped_column("ALEGERI", Integer, nullable=False, default=1)


class Disponibilitate(Base):
    """Orele marcate de un profesor; o oră fără rând e disponibilă."""

    __tablename__ = "DISPONIBILITATE"
    __table_args__ = (
        UniqueConstraint("ID_PROFESOR", "ID_PERIOADA", "ZI", "ORA"),
        check_in("ZI", ZILE, "zi"),
        CheckConstraint(f'"ORA" >= {ORA_MIN} AND "ORA" < {ORA_MAX}', name="ora"),
        check_in("STARE", STARI_DISPONIBILITATE, "stare"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), nullable=False, index=True
    )
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False
    )
    zi: Mapped[str] = mapped_column("ZI", String(12), nullable=False)
    ora: Mapped[int] = mapped_column("ORA", Integer, nullable=False)
    stare: Mapped[str] = mapped_column("STARE", String(14), nullable=False)


class DisponibilitateStare(Base):
    """Profesorul și-a completat disponibilitatea (chiar dacă e disponibil oricând) și de unde."""

    __tablename__ = "DISPONIBILITATE_STARE"
    __table_args__ = (check_in("SURSA", SURSE_DISPONIBILITATE, "sursa"), {"info": {"grup": GRUP}})

    id_profesor: Mapped[int] = mapped_column(
        "ID_PROFESOR", Integer, ForeignKey("PROFESOR.ID_PROFESOR", ondelete="CASCADE"), primary_key=True
    )
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), primary_key=True
    )
    sursa: Mapped[str] = mapped_column("SURSA", String(10), nullable=False)
    completata_la: Mapped[datetime] = mapped_column("COMPLETATA_LA", DateTime, nullable=False)


class GenVarianta(Base):
    """Un orar candidat: rezultatul unei rulări, orarul actual (ca reper) sau o copie editată."""

    __tablename__ = "GEN_VARIANTA"
    __table_args__ = (check_in("SURSA", SURSE_VARIANTA, "sursa"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False, index=True
    )
    nume: Mapped[str] = mapped_column("NUME", String(120), nullable=False)
    sursa: Mapped[str] = mapped_column("SURSA", String(12), nullable=False)
    creata_la: Mapped[datetime] = mapped_column("CREATA_LA", DateTime, nullable=False)
    cost: Mapped[int | None] = mapped_column("COST", Integer)
    #: JSON: costul pe termeni și încălcările constrângerilor hard.
    raport: Mapped[str | None] = mapped_column("RAPORT", Text)
    publicata_la: Mapped[datetime | None] = mapped_column("PUBLICATA_LA", DateTime)


class GenPlasare(Base):
    __tablename__ = "GEN_PLASARE"
    __table_args__ = (
        check_in("ZI", ZILE, "zi"),
        check_in("PARITATE", FRECVENTE, "paritate", nullable=True),
        {"info": {"grup": GRUP}},
    )

    id_varianta: Mapped[int] = mapped_column(
        "ID_VARIANTA", Integer, ForeignKey("GEN_VARIANTA.ID", ondelete="CASCADE"), primary_key=True
    )
    id_activitate: Mapped[int] = mapped_column(
        "ID_ACTIVITATE", Integer, ForeignKey("ACTIVITATE.ID_ACTIVITATE", ondelete="CASCADE"), primary_key=True
    )
    zi: Mapped[str] = mapped_column("ZI", String(12), nullable=False)
    ora: Mapped[int] = mapped_column("ORA", Integer, nullable=False)
    paritate: Mapped[str | None] = mapped_column("PARITATE", String(2))
    id_sala: Mapped[int | None] = mapped_column("ID_SALA", Integer, ForeignKey("SALA.ID_SALA"))
    blocat_timp: Mapped[bool] = mapped_column("BLOCAT_TIMP", Boolean, nullable=False, default=False, server_default=false())
    blocat_sala: Mapped[bool] = mapped_column("BLOCAT_SALA", Boolean, nullable=False, default=False, server_default=false())


class GenRulare(Base):
    """Un job al generatorului; coada e chiar tabela (worker-ul ia rânduri cu SKIP LOCKED)."""

    __tablename__ = "GEN_RULARE"
    __table_args__ = (
        check_in("STARE", STARI_RULARE, "stare"),
        check_in("FEL", FELURI_RULARE, "fel"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_perioada: Mapped[int] = mapped_column(
        "ID_PERIOADA", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="CASCADE"), nullable=False, index=True
    )
    fel: Mapped[str] = mapped_column("FEL", String(14), nullable=False)
    stare: Mapped[str] = mapped_column("STARE", String(14), nullable=False, default="in_asteptare", index=True)
    #: JSON: limita de timp, firele, sămânța, ponderile, familiile elastice, vecinătatea.
    config: Mapped[str] = mapped_column("CONFIG", Text, nullable=False, default="{}")
    id_varianta_baza: Mapped[int | None] = mapped_column(
        "ID_VARIANTA_BAZA", Integer, ForeignKey("GEN_VARIANTA.ID", ondelete="SET NULL")
    )
    id_varianta_rezultat: Mapped[int | None] = mapped_column(
        "ID_VARIANTA_REZULTAT", Integer, ForeignKey("GEN_VARIANTA.ID", ondelete="SET NULL")
    )
    #: JSON: etapa, costul curent, marginea, timpul, istoricul costului.
    progres: Mapped[str | None] = mapped_column("PROGRES", Text)
    #: JSON: preverificări, nucleul de conflict, mesajul de eroare.
    rezultat: Mapped[str | None] = mapped_column("REZULTAT", Text)
    anulare: Mapped[bool] = mapped_column("ANULARE", Boolean, nullable=False, default=False, server_default=false())
    creata_de: Mapped[str | None] = mapped_column("CREATA_DE", String(120))
    creata_la: Mapped[datetime] = mapped_column("CREATA_LA", DateTime, nullable=False)
    pornita_la: Mapped[datetime | None] = mapped_column("PORNITA_LA", DateTime)
    terminata_la: Mapped[datetime | None] = mapped_column("TERMINATA_LA", DateTime)
