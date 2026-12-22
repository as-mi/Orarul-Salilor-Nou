"""Citirea CSV-ului cu departamentele voluntarilor: `email_asmi,departament`, câte un voluntar pe rând.

Departamentul se recunoaște după nume, cheie sau inițiale, fără diacritice și majuscule
(„Design & PR”, „design-pr”, „HR”). Separatorul e `,`, `;` sau tab (Excelul românesc salvează cu `;`)."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field

from .import_calendar import EroareFisier, _simplu, _text

COLOANE = {
    "email": {"email asmi", "email", "e-mail", "mail", "adresa", "adresa de email", "email asmi.ro"},
    "departament": {"departament", "departamentul", "dep", "department"},
}

MODEL_CSV = "email_asmi,departament\nprenume.nume@asmi.ro,Design & PR\nalt.voluntar@asmi.ro,Educațional\n"

EMAIL = re.compile(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+")


@dataclass
class Rand:
    nr: int
    email: str
    departament: str


@dataclass
class Rezultat:
    randuri: list[Rand] = field(default_factory=list)
    erori: list[tuple[int, str]] = field(default_factory=list)


def citeste(nume: str, continut: bytes) -> Rezultat:
    if not nume.lower().endswith((".csv", ".txt")):
        raise EroareFisier("doar fișiere .csv")
    text = _text(continut)
    if not text.strip():
        raise EroareFisier("fișierul e gol")
    prima = text.split("\n", 1)[0]
    separator = max((";", ",", "\t"), key=prima.count)
    cititor = csv.reader(io.StringIO(text), delimiter=separator)
    cap = next(cititor)
    index: dict[str, int] = {}
    for i, c in enumerate(cap):
        for camp, variante_cap in COLOANE.items():
            if _simplu(c) in variante_cap and camp not in index:
                index[camp] = i
    start = 2
    if len(index) < 2:
        # fără cap de tabel: primul rând e deja un voluntar, dacă arată ca unul
        if len(cap) >= 2 and EMAIL.fullmatch(cap[0].strip()):
            index, start = {"email": 0, "departament": 1}, 1
            cititor = csv.reader(io.StringIO(text), delimiter=separator)
        else:
            raise EroareFisier("lipsesc coloanele „email_asmi” și „departament”; descarcă modelul ca să vezi capul de tabel")
    rez = Rezultat()
    for nr, valori in enumerate(cititor, start=start):
        if not any(v.strip() for v in valori):
            continue
        email = valori[index["email"]].strip() if index["email"] < len(valori) else ""
        dep = valori[index["departament"]].strip() if index["departament"] < len(valori) else ""
        if not EMAIL.fullmatch(email):
            rez.erori.append((nr, f"„{email}” nu e o adresă de email" if email else "lipsește emailul"))
        elif not dep:
            rez.erori.append((nr, f"lipsește departamentul lui {email.lower()}"))
        else:
            rez.randuri.append(Rand(nr, email.lower(), dep))
    return rez


def _compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _simplu(s))


def variante(nume: str, cheie: str) -> set[str]:
    """Cum poate fi scris un departament: numele, cheia, inițialele („Human Resources” → „hr”)."""
    cuvinte = [c for c in re.split(r"[^a-z0-9]+", _simplu(nume)) if c]
    return {_compact(nume), _compact(cheie), "".join(c[0] for c in cuvinte)} - {""}


def potrivire(text: str) -> str:
    """Forma în care se compară ce a scris cineva cu `variante`."""
    return _compact(text)
