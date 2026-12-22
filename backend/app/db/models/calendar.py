"""Calendarul ASMI (evenimente publice sau pentru anumite grupuri) și rezervările de săli."""
from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, LargeBinary, String, Text, Time, UniqueConstraint, false, true,
)
from sqlalchemy.orm import Mapped, deferred, mapped_column

from ..base import Base, check_in
from ..vocabular import CATEGORII_EVENIMENT, TIPURI_LOC, TIPURI_PUBLIC

GRUP = "calendar"


class BannerEveniment(Base):
    """Imaginea pusă în locul titlului unui eveniment (în fereastra lui). Una poate fi folosită
    de mai multe evenimente (ediții copiate prin completarea titlului); cele nefolosite se șterg."""

    __tablename__ = "BANNER_EVENIMENT"
    __table_args__ = ({"info": {"grup": GRUP}},)

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    tip_mime: Mapped[str] = mapped_column("TIP_MIME", String(20), nullable=False)
    date: Mapped[bytes] = deferred(mapped_column("DATE", LargeBinary, nullable=False))
    marime: Mapped[int] = mapped_column("MARIME", Integer, nullable=False)
    latime: Mapped[int] = mapped_column("LATIME", Integer, nullable=False)
    inaltime: Mapped[int] = mapped_column("INALTIME", Integer, nullable=False)
    sha256: Mapped[str] = mapped_column("SHA256", String(64), nullable=False, unique=True)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)


class Eveniment(Base):
    __tablename__ = "EVENIMENT"
    __table_args__ = (
        check_in("CATEGORIE", tuple(CATEGORII_EVENIMENT), "categorie"),
        check_in("TIP_LOC", tuple(TIPURI_LOC), "tip_loc", nullable=True),
        CheckConstraint("length(\"CULOARE\") = 7 AND \"CULOARE\" LIKE '#%'", name="culoare"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    titlu: Mapped[str] = mapped_column("TITLU", String(160), nullable=False)
    descriere: Mapped[str | None] = mapped_column("DESCRIERE", Text)
    inceput: Mapped[datetime] = mapped_column("INCEPUT", DateTime, nullable=False, index=True)
    sfarsit: Mapped[datetime] = mapped_column("SFARSIT", DateTime, nullable=False, index=True)
    toata_ziua: Mapped[bool] = mapped_column("TOATA_ZIUA", Boolean, nullable=False, default=False, server_default=false())
    #: „sala” (rezervată, din REZERVARE_SALA), „online”, „extern” sau NULL (nespecificat).
    tip_loc: Mapped[str | None] = mapped_column("TIP_LOC", String(8))
    #: Online: platforma („Google Meet”); extern: adresa / numele locului.
    loc: Mapped[str | None] = mapped_column("LOC", String(160))
    #: Online: linkul de intrare; extern: linkul spre hartă (Google Maps, …).
    link_loc: Mapped[str | None] = mapped_column("LINK_LOC", String(500))
    #: Pagina cu mai multe detalii despre eveniment (formular de înscriere, postare, site).
    link: Mapped[str | None] = mapped_column("LINK", String(500))
    categorie: Mapped[str] = mapped_column(
        "CATEGORIE", String(16), nullable=False, default="activitate", server_default="activitate"
    )
    #: False = vizibil doar publicurilor din EVENIMENT_PUBLIC (și adminilor).
    public: Mapped[bool] = mapped_column("PUBLIC", Boolean, nullable=False, default=True)
    #: Culoarea aleasă (#rrggbb, litere mici); NULL = culoarea categoriei.
    culoare: Mapped[str | None] = mapped_column("CULOARE", String(7))
    #: Se repetă în fiecare an la aceeași dată (de la anul lui încolo).
    repeta_anual: Mapped[bool] = mapped_column("REPETA_ANUAL", Boolean, nullable=False, default=False, server_default=false())
    #: Bannerul arătat în locul titlului (opțional).
    id_banner: Mapped[int | None] = mapped_column(
        "ID_BANNER", Integer, ForeignKey("BANNER_EVENIMENT.ID", ondelete="SET NULL"), index=True
    )
    creat_de: Mapped[str] = mapped_column("CREAT_DE", String(120), nullable=False)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)


class EvenimentPublic(Base):
    __tablename__ = "EVENIMENT_PUBLIC"
    __table_args__ = (
        UniqueConstraint("ID_EVENIMENT", "TIP", "VALOARE"),
        check_in("TIP", TIPURI_PUBLIC, "tip"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_eveniment: Mapped[int] = mapped_column(
        "ID_EVENIMENT", Integer, ForeignKey("EVENIMENT.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    tip: Mapped[str] = mapped_column("TIP", String(12), nullable=False)
    valoare: Mapped[str] = mapped_column("VALOARE", String(60), nullable=False, default="", server_default="")


class RezervareSala(Base):
    """O sală ocupată în afara orarului: pe o dată sau, cu REPETA_PANA, săptămânal (aceeași zi
    a săptămânii) până la acea dată inclusiv."""

    __tablename__ = "REZERVARE_SALA"
    __table_args__ = {"info": {"grup": GRUP}}

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_sala: Mapped[int] = mapped_column(
        "ID_SALA", Integer, ForeignKey("SALA.ID_SALA", ondelete="CASCADE"), nullable=False, index=True
    )
    data: Mapped[date] = mapped_column("DATA", Date, nullable=False, index=True)
    ora_inceput: Mapped[time] = mapped_column("ORA_INCEPUT", Time, nullable=False)
    ora_sfarsit: Mapped[time] = mapped_column("ORA_SFARSIT", Time, nullable=False)
    repeta_pana: Mapped[date | None] = mapped_column("REPETA_PANA", Date)
    motiv: Mapped[str] = mapped_column("MOTIV", String(160), nullable=False, default="", server_default="")
    #: Rezervarea făcută de un eveniment din calendar; dispare odată cu el.
    id_eveniment: Mapped[int | None] = mapped_column(
        "ID_EVENIMENT", Integer, ForeignKey("EVENIMENT.ID", ondelete="CASCADE"), unique=True
    )
    #: Unde se arată rezervarea (pe lângă panoul de admin): în Calendarul ASMI și/sau pe orarul sălii.
    in_calendar: Mapped[bool] = mapped_column("IN_CALENDAR", Boolean, nullable=False, default=False, server_default=false())
    in_orar_sala: Mapped[bool] = mapped_column("IN_ORAR_SALA", Boolean, nullable=False, default=False, server_default=false())
    #: False = o văd doar publicurile din REZERVARE_PUBLIC (și adminii).
    public: Mapped[bool] = mapped_column("PUBLIC", Boolean, nullable=False, default=True, server_default=true())
    creata_de: Mapped[str] = mapped_column("CREATA_DE", String(120), nullable=False)
    creata_la: Mapped[datetime] = mapped_column("CREATA_LA", DateTime, nullable=False)


class RezervarePublic(Base):
    """Pentru cine e o rezervare privată (aceleași tipuri ca la evenimente)."""

    __tablename__ = "REZERVARE_PUBLIC"
    __table_args__ = (
        UniqueConstraint("ID_REZERVARE", "TIP", "VALOARE"),
        check_in("TIP", TIPURI_PUBLIC, "tip"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_rezervare: Mapped[int] = mapped_column(
        "ID_REZERVARE", Integer, ForeignKey("REZERVARE_SALA.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    tip: Mapped[str] = mapped_column("TIP", String(12), nullable=False)
    valoare: Mapped[str] = mapped_column("VALOARE", String(60), nullable=False, default="", server_default="")
