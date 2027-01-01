"""Contractul API al tutoriatelor: DTO-urile cererilor și ale răspunsurilor.

Tipurile TypeScript din `frontend/src/tutoriate/api.ts` le oglindesc unu la unu; o schimbare
aici se face și acolo. Valorile permise vin din vocabular (`app/db/vocabular.py`)."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from ..db.vocabular import DOMENIU_EMAIL_STUDENT, ORE_PRACTICA_MAX_GENERAL

StareCampanie = Literal["draft", "recrutare_deschisa", "selectie_si_planificare", "activ", "sesiune_incheiata"]
TipIntrebare = Literal["text", "single", "multi"]
StareAplicatie = Literal["in_asteptare", "acceptat", "asteptare", "respins"]
StareDerogare = Literal["ceruta", "aprobata", "respinsa"]
StareSlot = Literal["nu_pot", "nu_prefer"]
Zi = Literal["Luni", "Marti", "Miercuri", "Joi", "Vineri"]
FelExceptie = Literal["anulat", "mutat"]
StareRulare = Literal["in_asteptare", "ruleaza", "terminata", "esuata", "anulata"]

TEXT_SCURT = 500
TEXT_LUNG = 4000


# ---------------------------------------------------------------- campania


class ConfirmarePublicare(BaseModel):
    """Publicarea cu materii de gestionat manual, confirmată explicit de responsabil."""

    materii: list[str]
    de: str
    la: datetime


class Campanie(BaseModel):
    id: int
    an_univ: str
    semestru: int
    stare: StareCampanie
    creat_de: str
    creat_la: datetime
    nr_pozitii: int
    nr_aplicatii: int
    #: Aplicațiile încă neevaluate (`in_asteptare`).
    nr_aplicatii_noi: int
    confirmare_publicare: ConfirmarePublicare | None = None
    #: Termenul-limită al aplicațiilor (#45), cu fus (UTC); None = fără termen.
    termen_aplicare: datetime | None = None
    #: Formularul primește acum aplicații (recrutare deschisă și termenul netrecut).
    accepta_aplicatii: bool = False


class TermenAplicare(BaseModel):
    #: Momentul (de preferat cu fus); None șterge termenul.
    termen: datetime | None = None


class CampanieNoua(BaseModel):
    an_univ: str = Field(pattern=r"^\d{4}-\d{4}$")
    semestru: int = Field(ge=1, le=2)


class Pas(BaseModel):
    """Un pas rămas până la starea următoare („Adaugă cel puțin o poziție”)."""

    text: str
    facut: bool


class StareCampanieDetaliu(BaseModel):
    """Campania, tranzițiile posibile din starea ei și pașii rămași."""

    campanie: Campanie
    tranzitii: list[StareCampanie]
    pasi: list[Pas]


class Tranzitie(BaseModel):
    stare: StareCampanie


class Campanii(BaseModel):
    campanii: list[Campanie]


class BilantStergere(BaseModel):
    """Ce se pierde la ștergerea unei campanii (#56)."""
    nr_pozitii: int
    nr_intrebari: int
    nr_aplicatii: int
    nr_tutoriate: int
    nr_rulari: int
    #: Are aplicații sau tutoriate publicate: pagina cere o confirmare tastată.
    pierde_date: bool


# ---------------------------------------------------------------- pozițiile


class Pozitie(BaseModel):
    id: int
    id_materie: int
    materie: str
    specializare: str
    an_studiu: int
    serii: list[str]
    nr_tutoriate: int
    #: Câți aplicanți acceptați pot fi repartizați pe poziție (candidații).
    nr_tutori: int
    #: Câte tutoriate poate avea materia (2 la INFO, 1 la MATE și CTI) fără motiv.
    max_tutoriate: int = 1
    #: De ce depășește limita (doar când nr_tutoriate > max_tutoriate).
    motiv_peste_limita: str | None = None


class PozitieNoua(BaseModel):
    id_materie: int
    specializare: str = Field(min_length=1, max_length=16)
    an_studiu: int = Field(ge=1, le=6)
    #: Gol = toate seriile care au materia.
    serii: list[str] = Field(default_factory=list, max_length=20)
    #: Lipsă = cât permite specializarea (2 la INFO, 1 în rest).
    nr_tutoriate: int | None = Field(default=None, ge=1, le=10)


class PozitieModificare(BaseModel):
    serii: list[str] | None = Field(default=None, max_length=20)
    nr_tutoriate: int | None = Field(default=None, ge=1, le=10)
    #: Obligatoriu peste limita specializării (#43).
    motiv_peste_limita: str | None = Field(default=None, max_length=300)


class MaterieOrar(BaseModel):
    """O materie din orarul semestrului campaniei, pentru o specializare și un an."""

    id_materie: int
    materie: str
    specializare: str
    an_studiu: int
    serii: list[str]
    #: Poziția deja deschisă pentru materie, dacă există.
    id_pozitie: int | None
    #: Câte tutoriate poate avea materia (2 la INFO, 1 la MATE și CTI).
    max_tutoriate: int = 1


class Pozitii(BaseModel):
    pozitii: list[Pozitie]


class PozitiiDeschise(Pozitii):
    #: Câte poziții noi a deschis „Deschide o poziție la toate” (#53).
    deschise: int


class MateriiOrar(BaseModel):
    materii: list[MaterieOrar]


# ---------------------------------------------------------------- formularul


class Intrebare(BaseModel):
    id: int
    ordine: int
    tip: TipIntrebare
    text: str
    obligatorie: bool
    optiuni: list[str]


class IntrebareNoua(BaseModel):
    tip: TipIntrebare
    text: str = Field(min_length=1, max_length=TEXT_SCURT)
    obligatorie: bool = False
    optiuni: list[str] = Field(default_factory=list, max_length=30)


class OrdineIntrebari(BaseModel):
    ids: list[int]


class Intrebari(BaseModel):
    intrebari: list[Intrebare]
    #: Formularul se poate edita (campania e în `draft` sau `recrutare_deschisa`).
    editabil: bool
    #: Câte aplicații au fost deja trimise (avertisment la editare).
    nr_aplicatii: int


class ImportFormular(BaseModel):
    #: Campania din care se copiază întrebările formularului (#55).
    id_sursa: int


# ---------------------------------------------------------------- înscrierea


class PozitiePublica(BaseModel):
    """O materie din formularul de înscriere; formularul arată doar materiile eligibile."""

    id: int
    materie: str
    specializare: str
    an_studiu: int
    eligibil: bool
    #: De ce nu e eligibil („Ești în anul 1; materia e în anul 1.”).
    motiv: str | None
    #: Profesorii care predau materia în orar (sugestii pentru „profesorul la care ai luat nota”).
    profesori: list[str] = Field(default_factory=list)


class GrupaOptiune(BaseModel):
    id: int
    nume: str


class Certificat(BaseModel):
    """Certificatul de limbă engleză încărcat (fără conținut; se descarcă separat)."""

    nume: str
    marime: int
    incarcat_la: datetime


class SlotDisponibilitate(BaseModel):
    zi: Zi
    #: Ora (de început) din grila de disponibilitate: 8, 9, …, 20 (8–9 … 20–21).
    slot: int
    stare: StareSlot


TipSala = Literal["seminar", "laborator"]
#: Sala cerută în aplicație: și „oricare” (Nu contează, #59), care nu cere laborator.
TipSalaAplicatie = Literal["seminar", "laborator", "oricare"]
RE_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
#: Un telefon, fără spații, puncte, cratime și paranteze: românesc (07xx…, 02x…/03x…, cu 0, +40
#: sau 0040 în față) sau internațional (+ și prefixul țării).
RE_TELEFON_CURAT = re.compile(r"^(?:(?:\+40|0040|0)[237]\d{8}|\+(?!40)[1-9]\d{7,13})$")


def telefon_valid(v: str) -> bool:
    return bool(RE_TELEFON_CURAT.match(re.sub(r"[ .\-()]", "", v)))


class MaterieAleasa(BaseModel):
    id_pozitie: int
    #: Nota obținută la materie, între 1 și 10.
    nota: float
    #: Sala de care are nevoie pentru tutoriatul acestei materii.
    tip_sala: TipSalaAplicatie
    #: Profesorul la care a obținut nota.
    profesor: str = Field(min_length=2, max_length=120)

    @field_validator("nota")
    @classmethod
    def _nota_intre_1_si_10(cls, v: float) -> float:
        if not 1 <= v <= 10:
            raise ValueError(f"nota trebuie să fie între 1 și 10 (ai scris {v:g})")
        return v

    @field_validator("profesor")
    @classmethod
    def _profesor(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("scrie numele profesorului la care ai obținut nota")
        return v


class AplicatieTrimisa(BaseModel):
    #: {id_intrebare: text | [opțiuni]}
    raspunsuri: dict[str, str | list[str]] = Field(default_factory=dict)
    materii: list[MaterieAleasa] = Field(min_length=1, max_length=20)
    disponibilitate: list[SlotDisponibilitate] = Field(default_factory=list, max_length=60)
    telefon: str = Field(max_length=20)
    #: Emailul instituțional, opțional (emailul contului rămâne cel de contact și nu se schimbă).
    email_contact: str | None = Field(default=None, max_length=180)
    #: De câte ore de practică mai are nevoie (cel mult cât are stagiul).
    #: Câte ore de practică mai are nevoie; limita specializării se verifică la trimitere.
    ore_practica: int = Field(ge=0, le=ORE_PRACTICA_MAX_GENERAL)
    #: Emailurile prietenilor cu care ar vrea să țină tutoriatul (cel mult doi).
    prieteni: list[str] = Field(default_factory=list, max_length=2)
    #: „Sunt dispus să țin tutoriatul și în engleză” (INFO, anii 2–3); cere un certificat B2+.
    preda_engleza: bool = False
    #: Grupa în care e studentul (din anul campaniei); lipsă = cea din „Orarul meu”.
    id_grupa: int | None = None

    @field_validator("telefon")
    @classmethod
    def _telefon(cls, v: str) -> str:
        v = " ".join(v.split())
        if not telefon_valid(v):
            raise ValueError("numărul de telefon nu e valid (de exemplu 07xx xxx xxx sau +40 7xx xxx xxx)")
        return v

    @field_validator("email_contact")
    @classmethod
    def _email_institutional(cls, v: str | None) -> str | None:
        v = (v or "").strip().lower()
        if not v:
            return None
        if not re.fullmatch(rf"[^@\s]+@{re.escape(DOMENIU_EMAIL_STUDENT)}", v):
            raise ValueError(f"emailul instituțional se termină în @{DOMENIU_EMAIL_STUDENT}")
        return v


class MaterieAplicatie(BaseModel):
    id_pozitie: int
    materie: str
    eligibil: bool
    stare_derogare: StareDerogare | None
    justificare: str | None
    fortat: bool
    alocat: bool
    nota_obtinuta: float | None = None
    tip_sala: TipSalaAplicatie | None = None
    profesor: str | None = None
    #: Decizia pe materie (#50): `acceptat` / `respins`, None = ca aplicația.
    decizie: Literal["acceptat", "respins"] | None = None
    #: Starea efectivă la această materie (decizia, dacă aplicația e acceptată).
    stare: StareAplicatie = "in_asteptare"


class ContactTutor(BaseModel):
    telefon: str | None = None
    email_contact: str | None = None
    ore_practica: int | None = None
    prieteni: list[str] = Field(default_factory=list)
    preda_engleza: bool = False
    certificat: Certificat | None = None


class AplicatieMea(ContactTutor):
    id: int
    stare: StareAplicatie
    raspunsuri: dict[str, str | list[str]]
    materii: list[MaterieAplicatie]
    disponibilitate: list[SlotDisponibilitate]
    modificat_la: datetime


class Formular(BaseModel):
    """Ce vede un student pe `/tutoriate/aplica`."""

    campanie: Campanie | None
    #: Recrutarea e deschisă și contul are grupă: formularul se poate trimite.
    deschis: bool
    #: De ce nu se poate trimite (fără campanie, recrutare închisă, neconectat).
    motiv: str | None
    #: Ce nu e în regulă cu grupa aleasă („Alege-ți grupa.”, „… master …”); None = poate aplica.
    motiv_grupa: str | None = None
    grupa: str | None
    #: Emailul contului: e emailul de contact și nu se schimbă din formular.
    email_cont: str | None = None
    #: Maximul câmpului „de câte ore de practică mai ai nevoie”, după specializarea și anul grupei.
    ore_practica_maxime: int = ORE_PRACTICA_MAX_GENERAL
    #: Certificatul de engleză deja încărcat în această campanie.
    certificat: Certificat | None = None
    #: Formularul întreabă dacă ar ține tutoriatul și în engleză (INFO, anii 2 și 3).
    intreaba_engleza: bool = False
    #: Grupele din care se poate alege (licență, anul campaniei) și cea aleasă.
    grupe: list[GrupaOptiune] = Field(default_factory=list)
    id_grupa: int | None = None
    intrebari: list[Intrebare]
    pozitii: list[PozitiePublica]
    zile: list[Zi]
    #: Orele grilei de disponibilitate (8 … 20, din oră în oră).
    sloturi: list[int]
    #: Orele ocupate de orarul grupei proprii (punct de plecare pentru grilă).
    ocupate: list[SlotDisponibilitate]
    #: Orarul propriu (activitățile, ca în API-ul public), pentru „Vezi orarul meu” (#47).
    orar: list[dict[str, Any]] = Field(default_factory=list)
    aplicatie: AplicatieMea | None


# ---------------------------------------------------------------- selecția


class AplicatieRezumat(BaseModel):
    id: int
    nume: str
    email: str | None
    grupa: str | None
    an_studiu: int | None
    stare: StareAplicatie
    eligibil: bool
    derogare_ceruta: bool
    materii: list[MaterieAplicatie]
    nr_nu_pot: int
    nr_nu_prefer: int
    modificat_la: datetime


class RaspunsAfisat(BaseModel):
    intrebare: str
    raspuns: str | list[str]


class AplicatieDetaliu(AplicatieRezumat, ContactTutor):
    raspunsuri: list[RaspunsAfisat]
    disponibilitate: list[SlotDisponibilitate]
    nota: str | None
    #: Punctajul responsabililor pentru motivație și recomandare (1–10).
    punctaj: int | None = None
    #: Maximul de ore de practică al grupei aplicantului (#57).
    ore_practica_maxime: int = ORE_PRACTICA_MAX_GENERAL


class PaginaAplicatii(BaseModel):
    aplicatii: list[AplicatieRezumat]
    total: int
    pagina: int
    pe_pagina: int


class Evaluare(BaseModel):
    stare: StareAplicatie | None = None
    nota: str | None = Field(default=None, max_length=TEXT_LUNG)


class DecizieDerogare(BaseModel):
    #: `aprobata` / `respinsa`; `fortat` = eligibil forțat de responsabil (cu notă).
    stare: Literal["aprobata", "respinsa"] | None = None
    #: Acceptat / respins la această materie (#50); acceptarea acceptă și aplicația.
    decizie: Literal["acceptat", "respins"] | None = None
    fortat: bool | None = None
    nota: str | None = Field(default=None, max_length=TEXT_LUNG)


class Alocare(BaseModel):
    id_pozitii: list[int] = Field(max_length=20)


# ---------------------------------------------------------------- planificarea


class Sedinta(BaseModel):
    id_pozitie: int
    materie: str
    id_tutor: int
    tutor: str
    zi: Zi
    slot: int
    fixata: bool = False
    #: Câte grupe țintă au oră în slotul ședinței.
    conflicte: int = 0


class SedintaFixata(BaseModel):
    id_pozitie: int
    id_tutor: int
    zi: Zi
    slot: int


class AcoperireMaterie(BaseModel):
    id_pozitie: int
    materie: str
    nr_tutoriate: int
    #: Procentul studenților țintă acoperiți (ponderat cu NR_STUDENTI); ținta e 100%.
    procent: float
    grupe_neacoperite: list[str]
    #: Nu toți studenții pot ajunge la un tutoriat: responsabilii / CD-DD rezolvă de mână.
    de_gestionat: bool = False
    #: De ce („fără candidați”; altfel: grupele de mai sus n-au un slot liber).
    motiv: str | None = None


class Varianta(BaseModel):
    zi: Zi
    slot: int
    #: Grupele care ar pierde accesul la materie dacă tutoriatul se mută aici (gol = niciuna).
    grupe_pierdute: list[str] = Field(default_factory=list)


class TutoriatPropus(BaseModel):
    """Un tutoriat al propunerii: ședințele aceleiași poziții din același slot (1–3 tutori)."""

    id_pozitie: int
    materie: str
    zi: Zi
    slot: int
    id_tutori: list[int]
    tutori: list[str]
    #: Sala de care are nevoie (laborator dacă măcar un tutor cere laborator).
    tip_sala: TipSala
    #: 1–2 sloturi în care se poate muta (toți tutorii pot, există sală), întâi cele fără grupe pierdute.
    rezerve: list[Varianta] = Field(default_factory=list)


class RezultatPlanificare(BaseModel):
    fezabil: bool
    sedinte: list[Sedinta]
    penalizare: int
    acoperire: list[AcoperireMaterie]
    mesaj: str | None
    tutoriate: list[TutoriatPropus] = Field(default_factory=list)


class PornireRulare(BaseModel):
    id_campanie: int
    #: Confirmarea explicită că pozițiile fără niciun tutor alocat rămân neplanificate.
    confirmat: bool = False
    limita_secunde: int = Field(default=60, ge=5, le=600)
    #: Ședințele fixate de responsabil: rămân la re-rulare.
    fixate: list[SedintaFixata] = Field(default_factory=list, max_length=200)


class Rulare(BaseModel):
    id: int
    stare: StareRulare
    progres: int
    mesaj: str | None
    creat_la: datetime
    terminat_la: datetime | None
    rezultat: RezultatPlanificare | None


class VerificareMutare(BaseModel):
    sedinte: list[SedintaFixata] = Field(max_length=200)


class Conflict(BaseModel):
    id_pozitie: int
    id_tutor: int
    zi: Zi
    slot: int
    motiv: str


class RezultatVerificare(BaseModel):
    conflicte: list[Conflict]
    acoperire: list[AcoperireMaterie]
    tutoriate: list[TutoriatPropus] = Field(default_factory=list)
    #: Materiile de gestionat manual: publicarea cere confirmarea lor explicită.
    de_confirmat: list[str] = Field(default_factory=list)


class Publicare(BaseModel):
    sedinte: list[SedintaFixata] = Field(max_length=200)
    #: Confirmarea explicită că materiile de gestionat manual (sub țintă, fără tutoriate) rămân așa.
    confirm_de_gestionat: bool = False


class RezultatPublicare(BaseModel):
    publicate: int
    campanie: Campanie


# ---------------------------------------------------------------- tutoriatele publicate


class Anunt(BaseModel):
    id: int
    text: str
    autor: str | None
    creat_la: datetime


class AnuntNou(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Exceptie(BaseModel):
    id: int
    data: date
    fel: FelExceptie
    data_noua: date | None
    inceput_nou: str | None
    sfarsit_nou: str | None
    sala_noua: str | None
    motiv: str


class ExceptieNoua(BaseModel):
    data: date
    fel: FelExceptie
    data_noua: date | None = None
    inceput_nou: str | None = Field(default=None, pattern=r"^\d{1,2}:\d{2}$")
    sfarsit_nou: str | None = Field(default=None, pattern=r"^\d{1,2}:\d{2}$")
    id_sala_noua: int | None = None
    #: alternativ, slug-ul sălii (din lista publică `/api/orar/sali`)
    sala_slug: str | None = Field(default=None, max_length=120)
    motiv: str = Field(min_length=1, max_length=TEXT_SCURT)


class TutoriatPublic(BaseModel):
    id: int
    materie: str
    specializare: str
    serii: list[str]
    an_studiu: int | None
    tutori: list[str]
    zi: str
    inceput: str
    sfarsit: str
    sala: str | None
    sala_slug: str | None
    link_whatsapp: str | None
    link_github: str | None
    descriere: str | None
    ultimul_anunt: Anunt | None
    #: Excepțiile din săptămâna curentă (ședință anulată sau mutată).
    exceptii: list[Exceptie]
    #: Cheia din „Orarul meu” (USER.TUTORIATE_ALESE).
    cheie: str


class SerieMea(BaseModel):
    """Seria grupei salvate pe cont, pentru filtrul „doar ale mele”."""

    specializare: str
    an_studiu: int
    serie: str


class TutoriatePublice(BaseModel):
    campanie: Campanie | None
    #: `campanie` = tutoriatele publicate de campanie; `ocr` = cele citite de pe site-ul FMI.
    sursa: Literal["campanie", "ocr", "nimic"]
    tutoriate: list[TutoriatPublic]
    serie_mea: SerieMea | None = None
    #: Recrutarea tutorilor e deschisă (link spre `/tutoriate/aplica`).
    recrutare_deschisa: bool = False
    #: Termenul-limită al recrutării deschise (#45), pentru numărătoarea inversă.
    termen_aplicare: datetime | None = None
    #: Cheile tutoriatelor bifate în „Orarul meu” (abonarea din pagina publică).
    alese: list[str] = Field(default_factory=list)


class TutoriatMeu(TutoriatPublic):
    urmatoarea_sedinta: datetime | None
    anunturi: list[Anunt]
    toate_exceptiile: list[Exceptie]


class TutoriateleMele(BaseModel):
    tutoriate: list[TutoriatMeu]


class TutoriatModificare(BaseModel):
    link_whatsapp: str | None = Field(default=None, max_length=255)
    link_github: str | None = Field(default=None, max_length=255)
    descriere: str | None = Field(default=None, max_length=TEXT_LUNG)


# ---------------------------------------------------------------- criteriile de selecție


class Criteriu(BaseModel):
    cheie: str
    eticheta: str


class Criterii(BaseModel):
    """Criteriile de selecție, în ordinea de prioritate (primul decide, apoi următorul)."""

    criterii: list[Criteriu]


class CriteriiNoi(BaseModel):
    criterii: list[str] = Field(min_length=1, max_length=10)


class Punctaj(BaseModel):
    """Punctajul responsabililor pentru motivație și recomandare; null = șters."""

    punctaj: int | None = Field(default=None, ge=1, le=10)


class MaterieCandidat(BaseModel):
    """O materie aleasă de candidat, pentru „Extinde” din selecție (#62)."""
    id_pozitie: int
    materie: str
    specializare: str
    an_studiu: int
    nota: float | None
    profesor: str | None
    tip_sala: TipSalaAplicatie | None
    #: Starea efectivă la această materie (decizia, dacă aplicația e acceptată).
    stare: StareAplicatie


class CandidatPozitie(BaseModel):
    rang: int
    id_aplicatie: int
    nume: str
    grupa: str | None
    stare: StareAplicatie
    nota: float | None
    profesor: str | None
    #: Orele de practică de care mai are nevoie (declarate în formular).
    ore_practica: int | None
    #: Maximul de ore de practică al specializării și anului candidatului (#57).
    ore_practica_maxime: int = ORE_PRACTICA_MAX_GENERAL
    nr_materii: int
    #: Toate materiile alese de candidat (și cea de față), după nume (#62).
    materii: list[MaterieCandidat] = Field(default_factory=list)
    punctaj: int | None
    #: Eligibil (sau forțat / cu derogare aprobată): poate fi repartizat pe materie.
    poate_fi_alocat: bool
    alocat: bool


class CandidatiPozitie(BaseModel):
    id_pozitie: int
    materie: str
    specializare: str
    an_studiu: int
    nr_tutoriate: int
    criterii: list[Criteriu]
    candidati: list[CandidatPozitie]
