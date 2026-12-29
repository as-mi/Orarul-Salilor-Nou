"""Criteriile după care se ordonează candidații unei materii la selecția tutorilor (și la
planificare). Ordinea criteriilor o alege responsabilul, pe campanie; la egalitate pe un
criteriu decide următorul. Funcții pure."""
from __future__ import annotations

import json
from dataclasses import dataclass

#: Cheie → eticheta din interfață. Ordinea de aici e cea implicită.
CRITERII: dict[str, str] = {
    "nota": "Nota obținută la materie",
    "ore_practica": "Orele de practică de care mai are nevoie",
    "nr_materii": "Câte materii vrea (mai puține = prioritar)",
    "motivatie": "Motivație și recomandare (punctajul dat de responsabili)",
}
IMPLICITE: tuple[str, ...] = tuple(CRITERII)


@dataclass(frozen=True)
class Candidat:
    id_aplicatie: int
    nota: float | None
    ore_practica: int | None
    #: La câte materii a aplicat (cine vrea mai multe nu are prioritate la egalitate).
    nr_materii: int
    #: Punctajul responsabililor pentru motivație și recomandare (1–10), dacă l-au dat.
    punctaj: int | None


_LIPSA = float("inf")


def _valoare(c: Candidat, criteriu: str) -> float:
    """Valoarea de sortat crescător: cel mai bun candidat are valoarea cea mai mică; ce lipsește
    vine la urmă."""
    if criteriu == "nota":
        return -c.nota if c.nota is not None else _LIPSA
    if criteriu == "ore_practica":
        return -c.ore_practica if c.ore_practica is not None else _LIPSA
    if criteriu == "nr_materii":
        return c.nr_materii
    return -c.punctaj if c.punctaj is not None else _LIPSA


def ordoneaza(candidati: list[Candidat], criterii: tuple[str, ...] | list[str]) -> list[Candidat]:
    """Candidații, de la cel mai potrivit, după criterii în ordinea dată (apoi după aplicație)."""
    return sorted(candidati, key=lambda c: (*(_valoare(c, k) for k in criterii), c.id_aplicatie))


def valideaza(criterii: list[str]) -> tuple[str, ...]:
    """Ordinea primită trebuie să conțină fiecare criteriu o singură dată."""
    if sorted(criterii) != sorted(IMPLICITE):
        raise ValueError("ordinea trebuie să conțină fiecare criteriu o singură dată: " + ", ".join(IMPLICITE))
    return tuple(criterii)


def din_json(text: str | None) -> tuple[str, ...]:
    """Ordinea salvată pe campanie; implicită dacă lipsește sau nu e validă."""
    try:
        return valideaza(json.loads(text or "[]"))
    except (ValueError, TypeError):
        return IMPLICITE
