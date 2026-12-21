"""Logica pură a campaniei de tutoriate: stările și tranzițiile.

    draft → recrutare_deschisa → selectie_si_planificare → activ → sesiune_incheiata

Întoarcerile au sens doar unde nu pierd nimic: recrutarea se poate închide înapoi în ciornă sau
redeschide din selecție, iar o campanie activă se poate întoarce în selecție pentru o
re-planificare (re-publicarea înlocuiește doar tutoriatele ei). Sesiunea încheiată e finală.
"""
from __future__ import annotations

from dataclasses import dataclass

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
) -> tuple[bool, str | None]:
    """Poate un student ține tutoriatul unei poziții? Da, dacă e într-un an mai mare decât al
    materiei și la aceeași specializare. Altfel, motivul (pentru formular și pentru responsabili);
    o materie neeligibilă se poate cere doar cu derogare."""
    if an_user is None or not specializare_user:
        return False, "Grupa ta nu are anul sau specializarea cunoscute."
    if specializare_user != specializare_pozitie:
        return False, f"Ești la {specializare_user}; materia e la {specializare_pozitie}."
    if an_user <= an_pozitie:
        return False, f"Ești în anul {an_user}; materia e în anul {an_pozitie}."
    return True, None
