"""4.3 Conturi, sesiuni, permisiuni. Sesiunea rămâne în cookie-ul semnat (app/auth.py); contul
se creează la intrare (app/conturi.py), iar drepturile se calculează în app/permisiuni.py."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import CHEI_PERMISIUNE, ROLURI

GRUP = "conturi"


class User(Base):
    __tablename__ = "USER"
    __table_args__ = (check_in("ROL", ROLURI, "rol"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    nume: Mapped[str] = mapped_column("NUME", String(120), nullable=False)
    email: Mapped[str | None] = mapped_column("EMAIL", String(180), unique=True)
    #: Doar pentru adminul local de avarie.
    parola_hash: Mapped[str | None] = mapped_column("PAROLA_HASH", String(255))
    rol: Mapped[str] = mapped_column(
        "ROL", String(12), nullable=False, default="student", server_default="student"
    )
    id_grupa: Mapped[int | None] = mapped_column(
        "ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="SET NULL"), index=True
    )
    semigrupa: Mapped[str | None] = mapped_column("SEMIGRUPA", String(8))
    #: „Orarul meu”: cheile orelor scoase (listă JSON, vezi `app/domain/personalizare.py`).
    ascunse: Mapped[str | None] = mapped_column("ASCUNSE", Text)
    #: Numele complet al profesorului, pentru rolul profesor.
    profesor: Mapped[str | None] = mapped_column("PROFESOR", String(120))
    orar_automat: Mapped[bool] = mapped_column(
        "ORAR_AUTOMAT", Boolean, nullable=False, default=True, server_default=true()
    )
    orar_ales: Mapped[int | None] = mapped_column(
        "ORAR_ALES", Integer, ForeignKey("PERIOADA.ID_PERIOADA", ondelete="SET NULL")
    )
    #: „Orarul meu”: cheile tutoriatelor bifate (listă JSON); tutoriatele sunt ascunse implicit.
    tutoriate_alese: Mapped[str | None] = mapped_column("TUTORIATE_ALESE", Text)
    sso_sub: Mapped[str | None] = mapped_column("SSO_SUB", String(64), unique=True)
    #: Profesorul pentru care contul a cerut rolul de profesor; NULL = nicio cerere în așteptare.
    #: Legătura aprobată e PROFESOR.ID_USER.
    id_profesor_cerut: Mapped[int | None] = mapped_column(
        "ID_PROFESOR_CERUT",
        Integer,
        ForeignKey("PROFESOR.ID_PROFESOR", ondelete="SET NULL", use_alter=True),
    )
    #: JSON {"realm": [...], "client": [...]}: rolurile din SSO la ultima cerere a contului.
    #: Doar pentru afișare în „Utilizatori”; drepturile unei cereri vin din sesiunea ei.
    roluri_sso: Mapped[str | None] = mapped_column("ROLURI_SSO", Text)
    #: Departamentul voluntarului (ales din „Orarul meu” sau pus de admin); vezi models/voluntari.py.
    id_departament: Mapped[int | None] = mapped_column(
        "ID_DEPARTAMENT", Integer, ForeignKey("DEPARTAMENT.ID", ondelete="SET NULL"), index=True
    )


class OraAdaugata(Base):
    """O oră a altei grupe (altă serie, alt an) adăugată în „Orarul meu”.

    E o legătură, nu o copie: ora se caută la fiecare afișare în orarul curent al grupei sursă,
    după cheia ei, deci sala sau profesorul schimbate la un reimport apar singure. Dacă ora nu
    se mai găsește (mutată în altă zi, alt an), „Orarul meu” arată `ETICHETA` cu un avertisment."""

    __tablename__ = "ORA_ADAUGATA"
    __table_args__ = (
        UniqueConstraint("ID_USER", "SURSA_SLUG", "CHEIE", name="uq_ora_adaugata"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_user: Mapped[int] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Slugul grupei de la care vine ora (`/api/orar/grupa/<slug>`).
    sursa_slug: Mapped[str] = mapped_column("SURSA_SLUG", String(200), nullable=False)
    #: Cheia orei în orarul grupei sursă (`app/domain/personalizare.py::cheie`).
    cheie: Mapped[str] = mapped_column("CHEIE", String(400), nullable=False)
    #: Ce era ora la adăugare („ProgAlgo seminar · Miercuri 14–16 · Grupa 242”).
    eticheta: Mapped[str] = mapped_column("ETICHETA", String(400), nullable=False)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False, server_default=func.now())


class SsoSesiune(Base):
    __tablename__ = "SSO_SESIUNE"
    __table_args__ = {"info": {"grup": GRUP}}

    #: Identificator opac, generat de server.
    id: Mapped[str] = mapped_column("ID", String(64), primary_key=True)
    id_user: Mapped[int] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Sesiunea Keycloak.
    sid: Mapped[str | None] = mapped_column("SID", String(64), index=True)
    refresh_token: Mapped[str | None] = mapped_column("REFRESH_TOKEN", Text)
    id_token: Mapped[str | None] = mapped_column("ID_TOKEN", Text)
    #: JSON cu cheile realm și client.
    roluri: Mapped[str] = mapped_column(
        "ROLURI", Text, nullable=False, default="{}", server_default="{}"
    )
    #: JSON din scope-ul orar-profile.
    profil: Mapped[str | None] = mapped_column("PROFIL", Text)
    creata_la: Mapped[datetime] = mapped_column("CREATA_LA", DateTime, nullable=False)
    verificat_la: Mapped[datetime] = mapped_column("VERIFICAT_LA", DateTime, nullable=False)
    expira_la: Mapped[datetime] = mapped_column("EXPIRA_LA", DateTime, nullable=False)


class PermisiuneModel(Base):
    __tablename__ = "PERMISIUNE"
    __table_args__ = (
        UniqueConstraint("ID_USER", "CHEIE"),
        check_in("CHEIE", CHEI_PERMISIUNE, "cheie"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_user: Mapped[int] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    cheie: Mapped[str] = mapped_column("CHEIE", String(30), nullable=False)
    acordat_de: Mapped[str] = mapped_column("ACORDAT_DE", String(120), nullable=False)
    acordat_la: Mapped[datetime] = mapped_column("ACORDAT_LA", DateTime, nullable=False)
