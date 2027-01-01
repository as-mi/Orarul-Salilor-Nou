"""Tutoriatele: ședințe săptămânale pe serii, ținute de studenți din anii mari.

Două surse:
- „Orarul tutoriatelor” publicat de FMI, citit odată cu orarul grupelor și trecut prin aceeași
  coadă de verificare (`ID_CITIRE`);
- campania ASMI a semestrului (`CAMPANIE_TUTORIATE`): pozițiile deschise, formularul de
  înscriere, aplicațiile, selecția și planificarea; publicarea scrie rânduri în TUTORIAT cu
  `ID_CAMPANIE` și `ID_POZITIE`.

Nu sunt ore din orar (nu au profesor, nu intră în ORA), dar ocupă săli: apar pe orarul sălii și
contează la sălile libere. Studenții le văd pe orarul grupei din seriile vizate, ascunse implicit
(fiecare bifează ce tutoriate vrea să vadă).
"""
from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, String, Text, Time,
    UniqueConstraint, false,
)
from sqlalchemy.orm import Mapped, deferred, mapped_column

from ..base import Base, check_in
from ..vocabular import (
    DECIZII_MATERIE, FELURI_EXCEPTIE_TUTORIAT, ORE_DISPONIBILITATE, STARI_APLICATIE,
    STARI_CAMPANIE_TUTORIATE, STARI_DEROGARE, STARI_DISPONIBILITATE_TUTOR, STARI_RULARE, TIPURI_INTREBARE,
    TIPURI_SALA_APLICATIE, TIPURI_SALA_TUTORIAT, ZILE,
    ZILE_GENERATOR,
)

GRUP = "tutoriate"



class CampanieTutoriate(Base):
    """Campania unui semestru: de la recrutare până la sesiune. Ținta e mereu ca toți studenții
    grupelor țintă să poată ajunge la măcar un tutoriat; ce nu se poate rămâne de gestionat manual."""

    __tablename__ = "CAMPANIE_TUTORIATE"
    __table_args__ = (
        check_in("STARE", STARI_CAMPANIE_TUTORIATE, "stare"),
        CheckConstraint('"SEMESTRU" IN (1, 2)', name="semestru"),
        Index(None, "AN_UNIV", "SEMESTRU"),
        {"info": {"grup": GRUP}},
    )

    id_campanie: Mapped[int] = mapped_column("ID_CAMPANIE", Integer, primary_key=True)
    an_univ: Mapped[str] = mapped_column("AN_UNIV", String(12), nullable=False)
    semestru: Mapped[int] = mapped_column("SEMESTRU", Integer, nullable=False)
    stare: Mapped[str] = mapped_column("STARE", String(24), nullable=False, default="draft", server_default="draft")
    creat_de: Mapped[str] = mapped_column("CREAT_DE", String(120), nullable=False)
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    #: Ordinea criteriilor de selecție a tutorilor (JSON, chei din `domain/criterii.py`); NULL = implicită.
    criterii: Mapped[str | None] = mapped_column("CRITERII", String(200))
    #: La ultima publicare: materiile rămase de gestionat manual (JSON, listă de texte), confirmate
    #: explicit de responsabil; NULL = publicată fără nimic de confirmat.
    confirmare_publicare: Mapped[str | None] = mapped_column("CONFIRMARE_PUBLICARE", Text)
    confirmat_de: Mapped[str | None] = mapped_column("CONFIRMAT_DE", String(120))
    confirmat_la: Mapped[datetime | None] = mapped_column("CONFIRMAT_LA", DateTime)
    #: Termenul-limită al aplicațiilor (#45), în UTC; după el formularul se închide singur.
    termen_aplicare: Mapped[datetime | None] = mapped_column("TERMEN_APLICARE", DateTime)


class PozitieTutoriat(Base):
    """O materie pentru care se caută tutori: specializarea și anul ei, seriile țintă și câte
    tutoriate (ședințe săptămânale) trebuie. Pragul se poate coborî doar cu motiv."""

    __tablename__ = "POZITIE_TUTORIAT"
    __table_args__ = (
        UniqueConstraint("ID_CAMPANIE", "ID_MATERIE", "SPECIALIZARE", "AN_STUDIU"),
        CheckConstraint('"NR_TUTORIATE" >= 1', name="nr_tutoriate"),
        {"info": {"grup": GRUP}},
    )

    id_pozitie: Mapped[int] = mapped_column("ID_POZITIE", Integer, primary_key=True)
    id_campanie: Mapped[int] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    id_materie: Mapped[int] = mapped_column(
        "ID_MATERIE", Integer, ForeignKey("MATERIE.ID_MATERIE", ondelete="CASCADE"), nullable=False
    )
    #: Codul specializării, ca la GRUPA.SPECIALIZARE.
    specializare: Mapped[str] = mapped_column("SPECIALIZARE", String(16), nullable=False)
    an_studiu: Mapped[int] = mapped_column("AN_STUDIU", Integer, nullable=False)
    #: Numerele seriilor țintă, separate prin virgulă: „13,14,15”.
    serii: Mapped[str] = mapped_column("SERII", String(80), nullable=False)
    nr_tutoriate: Mapped[int] = mapped_column("NR_TUTORIATE", Integer, nullable=False, default=1, server_default="1")
    #: De ce are materia mai multe tutoriate decât limita specializării (de ex. practica la CTI 2).
    motiv_peste_limita: Mapped[str | None] = mapped_column("MOTIV_PESTE_LIMITA", String(300))


class FormularIntrebare(Base):
    """O întrebare din formularul de înscriere. Întrebările de sistem (materiile, disponibilitatea)
    nu stau aici: le pune pagina, din poziții și din grila de disponibilitate."""

    __tablename__ = "FORMULAR_INTREBARE"
    __table_args__ = (check_in("TIP", TIPURI_INTREBARE, "tip"), {"info": {"grup": GRUP}})

    id_intrebare: Mapped[int] = mapped_column("ID_INTREBARE", Integer, primary_key=True)
    id_campanie: Mapped[int] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    ordine: Mapped[int] = mapped_column("ORDINE", Integer, nullable=False)
    tip: Mapped[str] = mapped_column("TIP", String(8), nullable=False)
    text: Mapped[str] = mapped_column("TEXT", String(500), nullable=False)
    obligatorie: Mapped[bool] = mapped_column(
        "OBLIGATORIE", Boolean, nullable=False, default=False, server_default=false()
    )
    #: Opțiunile (listă JSON de texte), pentru `single` și `multi`.
    optiuni: Mapped[str | None] = mapped_column("OPTIUNI", Text)


class AplicatieTutoriat(Base):
    """Înscrierea unui student ca tutore într-o campanie; una pe cont și campanie (a doua
    trimitere o actualizează). `ELIGIBIL` = toate materiile alese sunt eligibile;
    `DEROGARE_CERUTA` = măcar una cere derogare. Justificarea și starea derogării sunt pe
    materie, în APLICATIE_MATERIE: o derogare se aprobă pentru o poziție, nu pentru tot."""

    __tablename__ = "APLICATIE_TUTORIAT"
    __table_args__ = (
        UniqueConstraint("ID_CAMPANIE", "ID_USER"),
        check_in("STARE", STARI_APLICATIE, "stare"),
        CheckConstraint('"PUNCTAJ" IS NULL OR "PUNCTAJ" BETWEEN 1 AND 10', name="punctaj"),
        {"info": {"grup": GRUP}},
    )

    id_aplicatie: Mapped[int] = mapped_column("ID_APLICATIE", Integer, primary_key=True)
    id_campanie: Mapped[int] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    id_user: Mapped[int] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), nullable=False, index=True
    )
    #: Punctajul dat de responsabili motivației și recomandării (1–10); criteriu de selecție.
    punctaj: Mapped[int | None] = mapped_column("PUNCTAJ", Integer)
    #: Grupa aleasă în formular (de ea țin eligibilitatea, seria și orele ocupate ale tutorelui);
    #: NULL la aplicațiile vechi, care folosesc grupa din „Orarul meu”.
    id_grupa: Mapped[int | None] = mapped_column("ID_GRUPA", Integer, ForeignKey("GRUPA.ID_GRUPA", ondelete="SET NULL"))
    #: Răspunsurile la întrebările formularului: JSON {id_intrebare: text | [opțiuni]}.
    raspunsuri: Mapped[str] = mapped_column("RASPUNSURI", Text, nullable=False, default="{}", server_default="{}")
    stare: Mapped[str] = mapped_column(
        "STARE", String(14), nullable=False, default="in_asteptare", server_default="in_asteptare"
    )
    eligibil: Mapped[bool] = mapped_column("ELIGIBIL", Boolean, nullable=False, default=False, server_default=false())
    derogare_ceruta: Mapped[bool] = mapped_column(
        "DEROGARE_CERUTA", Boolean, nullable=False, default=False, server_default=false()
    )
    #: Nota internă a responsabililor; aplicantul nu o vede.
    nota: Mapped[str | None] = mapped_column("NOTA", Text)
    #: Datele de contact lăsate în formular.
    telefon: Mapped[str | None] = mapped_column("TELEFON", String(20))
    email_contact: Mapped[str | None] = mapped_column("EMAIL_CONTACT", String(180))
    #: De câte ore de practică mai are nevoie (prioritate la repartiție).
    ore_practica: Mapped[int | None] = mapped_column("ORE_PRACTICA", Integer)
    #: Emailurile prietenilor cu care vrea să țină tutoriatul (JSON, cel mult doi).
    prieteni: Mapped[str] = mapped_column("PRIETENI", Text, nullable=False, default="[]", server_default="[]")
    #: Vrea să țină tutoriat și în engleză (la INFO-EN); cere un certificat B2+ (CERTIFICAT_TUTOR).
    preda_engleza: Mapped[bool] = mapped_column(
        "PREDA_ENGLEZA", Boolean, nullable=False, default=False, server_default=false()
    )
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    modificat_la: Mapped[datetime] = mapped_column("MODIFICAT_LA", DateTime, nullable=False)


class CertificatTutor(Base):
    """Certificatul de limbă engleză (nivel cel puțin B2) încărcat de un aplicant, pentru
    tutoriatele în engleză. Unul pe cont și campanie; se încarcă înainte de trimiterea aplicației."""

    __tablename__ = "CERTIFICAT_TUTOR"
    __table_args__ = (UniqueConstraint("ID_CAMPANIE", "ID_USER"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_campanie: Mapped[int] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"), nullable=False,
    )
    id_user: Mapped[int] = mapped_column("ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), nullable=False)
    nume: Mapped[str] = mapped_column("NUME", String(200), nullable=False)
    tip_mime: Mapped[str] = mapped_column("TIP_MIME", String(40), nullable=False)
    marime: Mapped[int] = mapped_column("MARIME", Integer, nullable=False)
    date: Mapped[bytes] = deferred(mapped_column("DATE", LargeBinary, nullable=False))
    incarcat_la: Mapped[datetime] = mapped_column("INCARCAT_LA", DateTime, nullable=False)


class AplicatieMaterie(Base):
    """O poziție aleasă într-o aplicație, cu eligibilitatea, derogarea și alocarea ei."""

    __tablename__ = "APLICATIE_MATERIE"
    __table_args__ = (
        check_in("STARE_DEROGARE", STARI_DEROGARE, "stare_derogare", nullable=True),
        check_in("TIP_SALA", TIPURI_SALA_APLICATIE, "tip_sala", nullable=True),
        check_in("DECIZIE", DECIZII_MATERIE, "decizie", nullable=True),
        {"info": {"grup": GRUP}},
    )

    id_aplicatie: Mapped[int] = mapped_column(
        "ID_APLICATIE", Integer, ForeignKey("APLICATIE_TUTORIAT.ID_APLICATIE", ondelete="CASCADE"), primary_key=True
    )
    id_pozitie: Mapped[int] = mapped_column(
        "ID_POZITIE", Integer, ForeignKey("POZITIE_TUTORIAT.ID_POZITIE", ondelete="CASCADE"), primary_key=True,
        index=True,
    )
    eligibil: Mapped[bool] = mapped_column("ELIGIBIL", Boolean, nullable=False, default=False, server_default=false())
    #: NULL = nicio derogare cerută (materie eligibilă).
    stare_derogare: Mapped[str | None] = mapped_column("STARE_DEROGARE", String(10))
    justificare: Mapped[str | None] = mapped_column("JUSTIFICARE", Text)
    #: Eligibilitatea forțată de un responsabil, cu notă.
    fortat: Mapped[bool] = mapped_column("FORTAT", Boolean, nullable=False, default=False, server_default=false())
    #: Aplicantul acceptat a fost alocat pe această poziție.
    alocat: Mapped[bool] = mapped_column("ALOCAT", Boolean, nullable=False, default=False, server_default=false())
    #: Nota obținută la materie (1–10).
    nota_obtinuta: Mapped[float | None] = mapped_column("NOTA_OBTINUTA", Numeric(4, 2, asdecimal=False))
    #: Sala de care are nevoie tutorele pentru această materie; „oricare” = Nu contează (#59).
    tip_sala: Mapped[str | None] = mapped_column("TIP_SALA", String(10))
    #: Profesorul la care a obținut nota.
    profesor: Mapped[str | None] = mapped_column("PROFESOR", String(120))
    #: Acceptat / respins la această materie (#50); NULL = ca aplicația.
    decizie: Mapped[str | None] = mapped_column("DECIZIE", String(10))


class AplicatieDisponibilitate(Base):
    """O oră (SLOT = ora de început, 8–20) în care aplicantul nu poate sau nu preferă; ora fără
    rând = disponibilă."""

    __tablename__ = "APLICATIE_DISPONIBILITATE"
    __table_args__ = (
        UniqueConstraint("ID_APLICATIE", "ZI", "SLOT"),
        check_in("ZI", ZILE_GENERATOR, "zi"),
        check_in("SLOT", ORE_DISPONIBILITATE, "slot"),
        check_in("STARE", STARI_DISPONIBILITATE_TUTOR, "stare"),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_aplicatie: Mapped[int] = mapped_column(
        "ID_APLICATIE", Integer, ForeignKey("APLICATIE_TUTORIAT.ID_APLICATIE", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    zi: Mapped[str] = mapped_column("ZI", String(10), nullable=False)
    #: Ora de început a slotului de 2 ore (8, 10, …, 18).
    slot: Mapped[int] = mapped_column("SLOT", Integer, nullable=False)
    stare: Mapped[str] = mapped_column("STARE", String(10), nullable=False)


class Tutoriat(Base):
    __tablename__ = "TUTORIAT"
    __table_args__ = (
        check_in("ZI_SAPTAMANA", ZILE, "zi"),
        check_in("TIP_SALA", TIPURI_SALA_TUTORIAT, "tip_sala", nullable=True),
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
    #: Sala de care are nevoie (campania ASMI); sala propriu-zisă o alege comisia de orare.
    tip_sala: Mapped[str | None] = mapped_column("TIP_SALA", String(10))
    #: Citirea din care vine; NULL = făcut altfel. „Aplică” înlocuiește doar tutoriatele
    #: semestrului venite dintr-o citire.
    id_citire: Mapped[int | None] = mapped_column(
        "ID_CITIRE", Integer, ForeignKey("CITIRE_WEB.ID_CITIRE", ondelete="SET NULL")
    )
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    #: Campania care l-a publicat; NULL = venit din citire (OCR). O re-publicare înlocuiește
    #: doar tutoriatele campaniei.
    id_campanie: Mapped[int | None] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"), index=True
    )
    id_pozitie: Mapped[int | None] = mapped_column(
        "ID_POZITIE", Integer, ForeignKey("POZITIE_TUTORIAT.ID_POZITIE", ondelete="SET NULL")
    )
    link_whatsapp: Mapped[str | None] = mapped_column("LINK_WHATSAPP", String(255))
    link_github: Mapped[str | None] = mapped_column("LINK_GITHUB", String(255))
    descriere: Mapped[str | None] = mapped_column("DESCRIERE", Text)


class Tutor(Base):
    """Cine ține un tutoriat: legătura cont ↔ tutoriat."""

    __tablename__ = "TUTOR"
    __table_args__ = {"info": {"grup": GRUP}}

    id_user: Mapped[int] = mapped_column(
        "ID_USER", Integer, ForeignKey("USER.ID", ondelete="CASCADE"), primary_key=True
    )
    id_tutoriat: Mapped[int] = mapped_column(
        "ID_TUTORIAT", Integer, ForeignKey("TUTORIAT.ID_TUTORIAT", ondelete="CASCADE"), primary_key=True, index=True
    )


class TutoriatExceptie(Base):
    """O ședință anulată sau mutată punctual, în săptămâna care conține `DATA` (data ședinței
    obișnuite). La `mutat`, ședința are loc la `DATA_NOUA`, între orele noi, în sala nouă."""

    __tablename__ = "TUTORIAT_EXCEPTIE"
    __table_args__ = (
        UniqueConstraint("ID_TUTORIAT", "DATA"),
        check_in("FEL", FELURI_EXCEPTIE_TUTORIAT, "fel"),
        CheckConstraint(
            "\"FEL\" = 'anulat' OR (\"DATA_NOUA\" IS NOT NULL AND \"ORA_INCEPUT_NOUA\" IS NOT NULL "
            "AND \"ORA_SFARSIT_NOUA\" IS NOT NULL)",
            name="mutat_complet",
        ),
        {"info": {"grup": GRUP}},
    )

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_tutoriat: Mapped[int] = mapped_column(
        "ID_TUTORIAT", Integer, ForeignKey("TUTORIAT.ID_TUTORIAT", ondelete="CASCADE"), nullable=False, index=True
    )
    data: Mapped[date] = mapped_column("DATA", Date, nullable=False)
    fel: Mapped[str] = mapped_column("FEL", String(8), nullable=False)
    data_noua: Mapped[date | None] = mapped_column("DATA_NOUA", Date)
    ora_inceput_noua: Mapped[time | None] = mapped_column("ORA_INCEPUT_NOUA", Time)
    ora_sfarsit_noua: Mapped[time | None] = mapped_column("ORA_SFARSIT_NOUA", Time)
    id_sala_noua: Mapped[int | None] = mapped_column(
        "ID_SALA_NOUA", Integer, ForeignKey("SALA.ID_SALA", ondelete="SET NULL")
    )
    motiv: Mapped[str] = mapped_column("MOTIV", String(500), nullable=False)
    creat_de: Mapped[int | None] = mapped_column("CREAT_DE", Integer, ForeignKey("USER.ID", ondelete="SET NULL"))
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)


class TutoriatAnunt(Base):
    """Un anunț scurt al tutorului (tematică, schimbare de sală sau link, resurse); text simplu."""

    __tablename__ = "TUTORIAT_ANUNT"
    __table_args__ = (Index(None, "ID_TUTORIAT", "CREAT_LA"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_tutoriat: Mapped[int] = mapped_column(
        "ID_TUTORIAT", Integer, ForeignKey("TUTORIAT.ID_TUTORIAT", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column("TEXT", String(1000), nullable=False)
    id_autor: Mapped[int | None] = mapped_column("ID_AUTOR", Integer, ForeignKey("USER.ID", ondelete="SET NULL"))
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)


class TutoriatPlanificare(Base):
    """O rulare a planificării, pe tiparul GEN_RULARE: coada e chiar tabela (worker-ul ia
    rânduri cu SKIP LOCKED); progresul, anularea și rezultatul (JSON) stau pe rând."""

    __tablename__ = "TUTORIAT_PLANIFICARE"
    __table_args__ = (check_in("STARE", STARI_RULARE, "stare"), Index(None, "ID_CAMPANIE", "CREAT_LA"), {"info": {"grup": GRUP}})

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True)
    id_campanie: Mapped[int] = mapped_column(
        "ID_CAMPANIE", Integer, ForeignKey("CAMPANIE_TUTORIATE.ID_CAMPANIE", ondelete="CASCADE"), nullable=False
    )
    stare: Mapped[str] = mapped_column("STARE", String(14), nullable=False, default="in_asteptare", index=True)
    progres: Mapped[int] = mapped_column("PROGRES", Integer, nullable=False, default=0, server_default="0")
    mesaj: Mapped[str | None] = mapped_column("MESAJ", String(500))
    limita_secunde: Mapped[int] = mapped_column("LIMITA_SECUNDE", Integer, nullable=False, default=60, server_default="60")
    #: JSON: ședințele fixate de responsabil ({id_pozitie, id_tutor, zi, slot}).
    fixate: Mapped[str] = mapped_column("FIXATE", Text, nullable=False, default="[]", server_default="[]")
    #: JSON: RezultatPlanificare (schema API).
    rezultat: Mapped[str | None] = mapped_column("REZULTAT", Text)
    anulare: Mapped[bool] = mapped_column("ANULARE", Boolean, nullable=False, default=False, server_default=false())
    creat_de: Mapped[str | None] = mapped_column("CREAT_DE", String(120))
    creat_la: Mapped[datetime] = mapped_column("CREAT_LA", DateTime, nullable=False)
    pornit_la: Mapped[datetime | None] = mapped_column("PORNIT_LA", DateTime)
    terminat_la: Mapped[datetime | None] = mapped_column("TERMINAT_LA", DateTime)
