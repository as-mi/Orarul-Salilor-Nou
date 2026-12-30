"""Logica pură a campaniei de tutoriate: stările și tranzițiile.

    draft → recrutare_deschisa → selectie_si_planificare → activ → sesiune_incheiata

Întoarcerile au sens doar unde nu pierd nimic: recrutarea se poate închide înapoi în ciornă sau
redeschide din selecție, iar o campanie activă se poate întoarce în selecție pentru o
re-planificare (re-publicarea înlocuiește doar tutoriatele ei). Sesiunea încheiată e finală.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from ..db.vocabular import (
    ANI_CU_TUTORIATE, ANI_CU_TUTORIATE_SPECIALIZARE, INTREBATI_DE_ENGLEZA, MAX_TUTORIATE_IMPLICIT, MAX_TUTORIATE_SPECIALIZARE,
    ORE_PRACTICA_MAX_GENERAL, ORE_PRACTICA_MAXIME, SPECIALIZARI_COMUNE,
)


def prieteni_din_json(text: str | None) -> list[str]:
    """Emailurile prietenilor salvați pe aplicație (JSON); orice altceva → listă goală."""
    try:
        r = json.loads(text or "[]")
    except ValueError:
        return []
    return [str(x) for x in r] if isinstance(r, list) else []


def max_tutoriate(specializare: str) -> int:
    """Câte tutoriate are cel mult o materie pe semestru: 2 la INFO, 1 la MATE, CTI și restul."""
    return MAX_TUTORIATE_SPECIALIZARE.get(specializare, MAX_TUTORIATE_IMPLICIT)


def ani_cu_tutoriate(specializare: str) -> tuple[int, ...]:
    return ANI_CU_TUTORIATE_SPECIALIZARE.get(specializare, ANI_CU_TUTORIATE)


def are_tutoriate(an_studiu: int, specializare: str) -> bool:
    """Anii 1 și 2 au tutoriate; la CTI și anul 3."""
    return an_studiu in ani_cu_tutoriate(specializare)


def e_master(nume_grupa: str | None) -> bool:
    """O grupă de master („Master 412 (NLP …)”); ca în `domain/transfer.py`, după primul cuvânt."""
    return bool(nume_grupa) and nume_grupa.split(maxsplit=1)[0].lower() == "master"


def domeniu(specializare: str | None) -> str | None:
    """Specializarea sub care se țin tutoriatele: INFO-EN e la comun cu INFO."""
    return SPECIALIZARI_COMUNE.get(specializare, specializare) if specializare else specializare


def ore_practica_maxime(specializare: str | None, an_studiu: int | None) -> int:
    """Câte ore de practică poate declara că mai are nevoie un student: 125 la matematică (MATE,
    MATE-APL, MATE-INFO) în anii 2–3, 160 la Informatică (și INFO-EN) în anii 2–3, 180 la CTI în
    anii 2–4; altfel maximul general."""
    ore, ani = ORE_PRACTICA_MAXIME.get(domeniu(specializare) or "", (ORE_PRACTICA_MAX_GENERAL, ()))
    return ore if an_studiu in ani else ORE_PRACTICA_MAX_GENERAL


def intreaba_engleza(specializare: str | None, an_studiu: int | None) -> bool:
    """Formularul îl întreabă dacă ar ține tutoriatul și în engleză (INFO, anii 2 și 3)."""
    spec, ani = INTREBATI_DE_ENGLEZA
    return specializare == spec and an_studiu in ani


def verifica_pozitia(specializare: str, an_studiu: int, nr_tutoriate: int, motiv_peste_limita: str | None = None) -> str | None:
    """Motivul pentru care o poziție nu respectă regulile campaniei, sau None. Limita de
    tutoriate a specializării se poate depăși doar cu motiv (#43)."""
    if (comun := domeniu(specializare)) != specializare:
        return f"{specializare} are tutoriatele la comun cu {comun}: deschide poziția la {comun}"
    if not are_tutoriate(an_studiu, specializare):
        ani = ", ".join(map(str, ani_cu_tutoriate(specializare)))
        return f"anul {an_studiu} nu are tutoriate la {specializare} (doar anii {ani})"
    n = max_tutoriate(specializare)
    if nr_tutoriate > n and not (motiv_peste_limita or "").strip():
        return (f"la {specializare} o materie are cel mult {n} {'tutoriat' if n == 1 else 'tutoriate'} pe semestru; "
                "pentru mai multe, scrie motivul")
    return None

STARI = ("draft", "recrutare_deschisa", "selectie_si_planificare", "activ", "sesiune_incheiata")

#: Tranzițiile permise: starea curentă → stările în care poate trece.
TRANZITII: dict[str, tuple[str, ...]] = {
    "draft": ("recrutare_deschisa",),
    "recrutare_deschisa": ("draft", "selectie_si_planificare"),
    "selectie_si_planificare": ("recrutare_deschisa", "activ"),
    "activ": ("selectie_si_planificare", "sesiune_incheiata"),
    "sesiune_incheiata": (),
}

ETICHETE = {
    "draft": "ciornă",
    "recrutare_deschisa": "recrutare deschisă",
    "selectie_si_planificare": "selecție și planificare",
    "activ": "activă",
    "sesiune_incheiata": "sesiune încheiată",
}

assert set(TRANZITII) == set(STARI)


class TranzitieRefuzata(ValueError):
    """Tranziția nu e permisă; mesajul e pentru utilizator."""


@dataclass(frozen=True)
class ContextCampanie:
    """Ce trebuie știut despre campanie ca să decizi o tranziție."""

    stare: str
    nr_pozitii: int = 0
    #: Există tutoriate publicate de campanie (rânduri TUTORIAT cu ID_CAMPANIE).
    planificare_publicata: bool = False
    #: Altă campanie din același semestru e deja activă.
    alta_activa: bool = False


def tranzitie(c: ContextCampanie, stare_noua: str) -> str:
    """Verifică trecerea campaniei în `stare_noua`; întoarce noua stare sau ridică
    `TranzitieRefuzata` cu motivul."""
    if stare_noua not in TRANZITII:
        raise TranzitieRefuzata(f"stare necunoscută: {stare_noua}")
    if stare_noua == c.stare:
        raise TranzitieRefuzata(f"campania e deja în starea „{ETICHETE[stare_noua]}”")
    if stare_noua not in TRANZITII[c.stare]:
        raise TranzitieRefuzata(
            f"din „{ETICHETE[c.stare]}” campania nu poate trece în „{ETICHETE[stare_noua]}”"
        )
    if stare_noua == "recrutare_deschisa" and c.nr_pozitii < 1:
        raise TranzitieRefuzata("recrutarea cere cel puțin o poziție deschisă")
    if stare_noua == "activ":
        if not c.planificare_publicata:
            raise TranzitieRefuzata("campania devine activă doar după publicarea planificării")
        if c.alta_activa:
            raise TranzitieRefuzata("o altă campanie e deja activă în acest semestru")
    return stare_noua


def tranzitii_posibile(c: ContextCampanie) -> list[str]:
    """Stările în care campania poate trece acum (fără cele refuzate de verificări)."""
    posibile = []
    for s in TRANZITII[c.stare]:
        try:
            posibile.append(tranzitie(c, s))
        except TranzitieRefuzata:
            pass
    return posibile


def termen_depasit(termen: datetime | None, acum: datetime) -> bool:
    """Termenul-limită al aplicațiilor a trecut (fără termen, nu trece niciodată)."""
    return termen is not None and acum >= termen


def accepta_aplicatii(stare: str, termen: datetime | None = None, acum: datetime | None = None) -> bool:
    """Formularul public primește aplicații doar cât recrutarea e deschisă și termenul-limită
    (#45), dacă există, n-a trecut. `termen` și `acum` sunt în UTC, fără fus."""
    return stare == "recrutare_deschisa" and not termen_depasit(termen, acum or acum_utc())


def acum_utc() -> datetime:
    """Acum, în UTC, fără fus (cum se păstrează termenele în baza de date)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def in_utc(t: datetime) -> datetime:
    """Un moment în UTC, fără fus; unul fără fus e deja în UTC."""
    return t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t


def formular_editabil(stare: str) -> bool:
    """Întrebările se pot edita doar înainte de selecție."""
    return stare in ("draft", "recrutare_deschisa")


def serii_text(serii: list[str] | tuple[str, ...]) -> str:
    """Seriile ca în coloana SERII: „13,14,15”, sortate numeric, fără duplicate."""
    return ",".join(sorted({x.strip() for x in serii if x.strip()}, key=lambda x: (len(x), x)))


def serii_lista(text: str | None) -> list[str]:
    return [x for x in (text or "").split(",") if x]


def eligibilitate(
    an_user: int | None, specializare_user: str | None, an_pozitie: int, specializare_pozitie: str,
    *, master: bool = False,
) -> tuple[bool, str | None]:
    """Poate un student ține tutoriatul unei poziții? Da, dacă e la licență, în același domeniu
    (INFO-EN e la comun cu INFO) și într-un an strict mai mare decât al materiei. Altfel, motivul."""
    if master:
        return False, "Studenții de la master nu pot ține tutoriate."
    if an_user is None or not specializare_user:
        return False, "Grupa ta nu are anul sau specializarea cunoscute."
    if an_user <= an_pozitie:
        return False, f"Ești în anul {an_user}; materia e în anul {an_pozitie}."
    if domeniu(specializare_user) == domeniu(specializare_pozitie):
        return True, None
    return False, f"Ești la {specializare_user}; materia e la {specializare_pozitie}."


#: Stările unei aplicații și unde poate trece fiecare. Orice decizie se poate revizui, dar o
#: aplicație nu sare înapoi „în așteptare” după ce a fost respinsă sau acceptată decât explicit.
STARI_APLICATIE = ("in_asteptare", "acceptat", "asteptare", "respins")
TRANZITII_APLICATIE: dict[str, tuple[str, ...]] = {
    "in_asteptare": ("acceptat", "asteptare", "respins"),
    "asteptare": ("acceptat", "respins", "in_asteptare"),
    "acceptat": ("asteptare", "respins", "in_asteptare"),
    "respins": ("acceptat", "asteptare", "in_asteptare"),
}

#: Când se pot evalua aplicațiile: din timpul recrutării până la publicare.
STARI_EVALUARE = ("recrutare_deschisa", "selectie_si_planificare")


def tranzitie_aplicatie(stare: str, noua: str) -> str:
    if noua not in TRANZITII_APLICATIE:
        raise TranzitieRefuzata(f"stare necunoscută: {noua}")
    if noua != stare and noua not in TRANZITII_APLICATIE[stare]:
        raise TranzitieRefuzata(f"aplicația nu poate trece din „{stare}” în „{noua}”")
    return noua


def poate_fi_alocat(eligibil: bool, fortat: bool, stare_derogare: str | None) -> bool:
    """Un aplicant acceptat se alocă pe o poziție doar dacă e eligibil, forțat eligibil de un
    responsabil sau are derogarea aprobată."""
    return eligibil or fortat or stare_derogare == "aprobata"


def acceptat_la_materie(stare_aplicatie: str, decizie: str | None) -> bool:
    """Tutorul e acceptat la o materie: aplicația e acceptată și materia nu e respinsă (#50)."""
    return stare_aplicatie == "acceptat" and decizie != "respins"


def stare_la_materie(stare_aplicatie: str, decizie: str | None) -> str:
    """Starea afișată pe o materie: decizia ei, dacă aplicația e acceptată; altfel starea aplicației."""
    if stare_aplicatie != "acceptat":
        return stare_aplicatie
    return "respins" if decizie == "respins" else "acceptat"


def verifica_pozitii_acoperite(fara_tutor: list[str], confirmat: bool) -> None:
    """Planificarea cere cel puțin un tutor pe fiecare poziție, sau confirmarea explicită că
    pozițiile fără tutor rămân neacoperite."""
    if fara_tutor and not confirmat:
        raise TranzitieRefuzata(
            "Poziții fără niciun tutor alocat: " + ", ".join(fara_tutor) + ". Alocă tutori sau confirmă explicit."
        )
