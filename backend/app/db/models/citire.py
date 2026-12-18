"""Citirile orarului de pe site-ul FMI: zona de lucru dintre OCR și import.

O citire (CITIRE_WEB) e cerută explicit de un admin și rulată de serviciul `cititor`. Rândurile
citite (CITIRE_RAND) stau aici, cu încrederea OCR-ului, până le verifică adminul; abia apoi
devin CSV și trec prin importul obișnuit. ORA nu primește nimic direct din OCR.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, check_in
from ..vocabular import CAMPURI_INVATATE, FELURI_RAND, STARI_CITIRE

GRUP = "citire"


class CitireWeb(Base):
    __tablename__ = "CITIRE_WEB"
    __table_args__ = (check_in("STARE", STARI_CITIRE, "stare"), {"info": {"grup": GRUP}})

    id_citire: Mapped[int] = mapped_column("ID_CITIRE", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    url_grupe: Mapped[str] = mapped_column("URL_GRUPE", String(255), nullable=False)
    url_profesori: Mapped[str] = mapped_column("URL_PROFESORI", String(255), nullable=False)
    #: Orarul tutoriatelor, opțional: fără el citirea nu atinge tutoriatele.
    url_tutoriate: Mapped[str | None] = mapped_column("URL_TUTORIATE", String(255))
    #: Tabelul oficial al sălilor găsit în orarul grupelor (de obicei pagina 2), JSON:
    #: `[["Amf.501", 122], ["L.414 Robotica", null], …]`. La „Aplică” completează SALA.NR_LOCURI.
    sali_tabel: Mapped[str | None] = mapped_column("SALI_TABEL", Text)
    stare: Mapped[str] = mapped_column("STARE", String(10), nullable=False, default="asteapta", index=True)
    #: Etapa curentă, în cuvinte („citesc paginile: 40 din 98”).
    progres: Mapped[str | None] = mapped_column("PROGRES", String(200))
    #: Etapa curentă (1–4, vezi `citire_web.worker.ETAPE`) și cât s-a făcut din ea (PAS din TOTAL).
    etapa: Mapped[int | None] = mapped_column("ETAPA", Integer)
    pas: Mapped[int | None] = mapped_column("PAS", Integer)
    total: Mapped[int | None] = mapped_column("TOTAL", Integer)
    #: Jurnalul rulării, câte o linie „HH:MM:SS mesaj” (ultimele linii, plafonat de worker).
    jurnal: Mapped[str | None] = mapped_column("JURNAL", Text)
    #: Când a luat-o serviciul cititor (CREAT_LA e momentul cererii).
    inceput_la: Mapped[datetime | None] = mapped_column("INCEPUT_LA", DateTime)
    eroare: Mapped[str | None] = mapped_column("EROARE", Text)
    #: Ce a ieșit din verificarea cu orarul profesorilor și avertismentele capturii, pe rânduri.
    raport: Mapped[str | None] = mapped_column("RAPORT", Text)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    terminat_la: Mapped[datetime | None] = mapped_column("TERMINAT_LA", DateTime)
    creat_de: Mapped[str | None] = mapped_column("CREAT_DE", String(120))


class CitireRand(Base):
    """O activitate citită de pe o pagină, cu coloanele șablonului CSV."""

    __tablename__ = "CITIRE_RAND"
    __table_args__ = (check_in("FEL", FELURI_RAND, "fel"), {"info": {"grup": GRUP}})

    id_rand: Mapped[int] = mapped_column("ID_RAND", Integer, primary_key=True)
    id_citire: Mapped[int] = mapped_column(
        "ID_CITIRE", Integer, ForeignKey("CITIRE_WEB.ID_CITIRE", ondelete="CASCADE"), nullable=False, index=True
    )
    #: `orar` (orarul grupelor, merge prin CSV în ORA) sau `tutoriat` (merge în TUTORIAT;
    #: formațiunea e titlul paginii, „Tutoriat (INFO seriile 13, 14, 15)”).
    fel: Mapped[str] = mapped_column("FEL", String(10), nullable=False, default="orar", server_default="orar")
    formatiune: Mapped[str] = mapped_column("FORMATIUNE", String(200), nullable=False)
    zi: Mapped[str] = mapped_column("ZI", String(12), nullable=False)
    ore: Mapped[str] = mapped_column("ORE", String(12), nullable=False)
    profesor: Mapped[str] = mapped_column("PROFESOR", String(200), nullable=False, default="")
    materie: Mapped[str] = mapped_column("MATERIE", String(200), nullable=False, default="")
    tip: Mapped[str] = mapped_column("TIP", String(24), nullable=False, default="")
    frecventa: Mapped[str] = mapped_column("FRECVENTA", String(12), nullable=False, default="")
    saptamani: Mapped[str] = mapped_column("SAPTAMANI", String(80), nullable=False, default="")
    semigrupa: Mapped[str] = mapped_column("SEMIGRUPA", String(12), nullable=False, default="")
    sala: Mapped[str] = mapped_column("SALA", String(80), nullable=False, default="")
    #: `seria_1` / `sgr_11` la opționale (vezi ORA.SECTIUNE).
    sectiune: Mapped[str] = mapped_column("SECTIUNE", String(16), nullable=False, default="", server_default="")
    incredere: Mapped[float] = mapped_column("INCREDERE", Float, nullable=False, default=0.0)
    #: Câmpurile pe care OCR-ul nu le-a putut confirma, separate prin virgulă.
    nesigure: Mapped[str] = mapped_column("NESIGURE", String(120), nullable=False, default="")
    #: Celula în imaginea paginii: `x0,y0,x1,y1`.
    bbox: Mapped[str] = mapped_column("BBOX", String(40), nullable=False, default="")
    #: Fișierul PNG al paginii, relativ la directorul citirii.
    pagina: Mapped[str] = mapped_column("PAGINA", String(80), nullable=False, default="")
    confirmat: Mapped[bool] = mapped_column("CONFIRMAT", Boolean, nullable=False, default=False, server_default=false())
    omis: Mapped[bool] = mapped_column("OMIS", Boolean, nullable=False, default=False, server_default=false())
    #: Ce a dat citirea automată (OCR, vocabular, orarul profesorilor), înaintea memoriei
    #: corecturilor și a oricărei corecturi a adminului. JSON: câmpurile din CAMPURI_INVATATE plus
    #: `nesigure` (listă). La „Aplică”, diferența față de rândul final e ce învață memoria.
    citit: Mapped[str | None] = mapped_column("CITIT", Text)
    #: Câmpurile completate sau confirmate de memoria corecturilor, separate prin virgulă.
    invatate: Mapped[str] = mapped_column("INVATATE", String(120), nullable=False, default="", server_default="")


class CorecturaOcr(Base):
    """Memoria corecturilor: ce a citit OCR-ul și ce a rămas după verificare, la importul unei
    citiri. Un rând pe (citire, câmp, citit, corect, context), cu de câte ori a apărut acolo.
    `corect == citit` înseamnă o valoare nesigură confirmată ca atare."""

    __tablename__ = "CORECTURA_OCR"
    __table_args__ = (
        UniqueConstraint("ID_CITIRE", "CAMP", "CITIT", "CORECT", "CONTEXT"),
        check_in("CAMP", CAMPURI_INVATATE, "camp"),
        {"info": {"grup": GRUP}},
    )

    id_corectura: Mapped[int] = mapped_column("ID_CORECTURA", Integer, primary_key=True)
    id_citire: Mapped[int] = mapped_column(
        "ID_CITIRE", Integer, ForeignKey("CITIRE_WEB.ID_CITIRE", ondelete="CASCADE"), nullable=False, index=True
    )
    camp: Mapped[str] = mapped_column("CAMP", String(16), nullable=False)
    citit: Mapped[str] = mapped_column("CITIT", String(200), nullable=False, index=True)
    corect: Mapped[str] = mapped_column("CORECT", String(200), nullable=False)
    #: Pentru profesor, materia rândului (`Popescu A` la BD e altcineva decât la Algebră); altfel gol.
    context: Mapped[str] = mapped_column("CONTEXT", String(200), nullable=False, default="", server_default="")
    nr: Mapped[int] = mapped_column("NR", Integer, nullable=False, default=1)
    invatat_la: Mapped[datetime] = mapped_column("INVATAT_LA", DateTime, nullable=False)
