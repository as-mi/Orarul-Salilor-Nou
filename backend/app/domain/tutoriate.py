"""Logica pură a campaniei de tutoriate: stările și tranzițiile.

    draft → recrutare_deschisa → selectie_si_planificare → activ → sesiune_incheiata

Întoarcerile au sens doar unde nu pierd nimic: recrutarea se poate închide înapoi în ciornă sau
redeschide din selecție, iar o campanie activă se poate întoarce în selecție pentru o
re-planificare (re-publicarea înlocuiește doar tutoriatele ei). Sesiunea încheiată e finală.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from ..db.vocabular import (
    ANI_CU_TUTORIATE, ANI_CU_TUTORIATE_SPECIALIZARE, MAX_TUTORIATE_IMPLICIT, MAX_TUTORIATE_SPECIALIZARE, TUTORI_IN_ENGLEZA,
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


def cere_engleza(specializare_user: str | None, specializare_pozitie: str) -> bool:
    """Tutoriatul se ține în engleză de cineva din altă specializare (INFO → INFO-EN): cere
    acordul de a preda în engleză și un certificat de nivel B2+."""
    return specializare_pozitie in TUTORI_IN_ENGLEZA and specializare_user != specializare_pozitie


def verifica_pozitia(specializare: str, an_studiu: int, nr_tutoriate: int) -> str | None:
    """Motivul pentru care o poziție nu respectă regulile campaniei, sau None."""
    if not are_tutoriate(an_studiu, specializare):
        ani = ", ".join(map(str, ani_cu_tutoriate(specializare)))
        return f"anul {an_studiu} nu are tutoriate la {specializare} (doar anii {ani})"
    n = max_tutoriate(specializare)
    if nr_tutoriate > n:
        return f"la {specializare} o materie are cel mult {n} {'tutoriat' if n == 1 else 'tutoriate'} pe semestru"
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


def accepta_aplicatii(stare: str) -> bool:
    """Formularul public primește aplicații doar cât recrutarea e deschisă."""
    return stare == "recrutare_deschisa"


def formular_editabil(stare: str) -> bool:
    """Întrebările se pot edita doar înainte de selecție."""
    return stare in ("draft", "recrutare_deschisa")


def prag_implicit(nr_tutoriate: int, praguri: tuple[int, int, int]) -> int:
    """Pragul de acoperire după câte tutoriate are o materie: 1 → primul, 2 → al doilea,
    3 sau mai multe → al treilea (implicit 80 / 90 / 95)."""
    return praguri[min(max(nr_tutoriate, 1), 3) - 1]


def prag_efectiv(nr_tutoriate: int, praguri: tuple[int, int, int], prag_override: int | None) -> int:
    return prag_override if prag_override is not None else prag_implicit(nr_tutoriate, praguri)


def serii_text(serii: list[str] | tuple[str, ...]) -> str:
    """Seriile ca în coloana SERII: „13,14,15”, sortate numeric, fără duplicate."""
    return ",".join(sorted({x.strip() for x in serii if x.strip()}, key=lambda x: (len(x), x)))


def serii_lista(text: str | None) -> list[str]:
    return [x for x in (text or "").split(",") if x]


def eligibilitate(
    an_user: int | None, specializare_user: str | None, an_pozitie: int, specializare_pozitie: str,
    *, master: bool = False,
) -> tuple[bool, str | None]:
    """Poate un student ține tutoriatul unei poziții? Da, dacă e la licență, la aceeași
    specializare și într-un an strict mai mare decât al materiei. Excepție: studenții de la INFO
    din anii 2 și 3 pot ține și la INFO-EN, în engleză (vezi `cere_engleza`). Altfel, motivul."""
    if master:
        return False, "Studenții de la master nu pot ține tutoriate."
    if an_user is None or not specializare_user:
        return False, "Grupa ta nu are anul sau specializarea cunoscute."
    if an_user <= an_pozitie:
        return False, f"Ești în anul {an_user}; materia e în anul {an_pozitie}."
    if specializare_user == specializare_pozitie:
        return True, None
    din, ani = TUTORI_IN_ENGLEZA.get(specializare_pozitie, (None, ()))
    if specializare_user == din and an_user in ani:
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


def verifica_pozitii_acoperite(fara_tutor: list[str], confirmat: bool) -> None:
    """Planificarea cere cel puțin un tutor pe fiecare poziție, sau confirmarea explicită că
    pozițiile fără tutor rămân neacoperite."""
    if fara_tutor and not confirmat:
        raise TranzitieRefuzata(
            "Poziții fără niciun tutor alocat: " + ", ".join(fara_tutor) + ". Alocă tutori sau confirmă explicit."
        )
