"""Personalizarea unui orar: cheia stabilă a unei activități și ce rămâne vizibil.

Port din `frontend/src/orar/Personalizare.tsx`: aceeași cheie (stabilă între importuri,
ID-urile se schimbă la fiecare import) și aceeași categorie (pachetul care deține ora).
Folosit de exportul în calendar și de „Orarul meu” salvat pe cont.
"""
from __future__ import annotations

import unicodedata


def _fara_diacritice(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def categorie(a: dict) -> str | None:
    """Categoria unei activități, după pachetul care o deține; None = nu e dintr-un pachet."""
    if a.get("pentru_tip") == "tutoriat":
        return "tutoriate"
    if a.get("pentru_tip") != "optional":
        return None
    p = _fara_diacritice(a.get("pentru") or "")
    if "limbi" in p:
        return "limbi"
    if "facultativ" in p:
        return "facultative"
    return "optionale"


def cheie(a: dict) -> str:
    """Aceeași cheie ca `cheie()` din `Personalizare.tsx`; secțiunea doar când există."""
    parti = [a["materie"], a.get("tip") or "", a["zi"], a["inceput"], a["sfarsit"], a.get("semigrupa") or ""]
    if a.get("sectiune"):
        parti.append(a["sectiune"])
    return "|".join(parti)


def vizibile(
    activitati: list[dict], ascunse: set[str], tutoriate_alese: set[str], *, orice: bool = False
) -> list[dict]:
    """Ce vede studentul: tutoriatele doar cele alese; restul, ce n-a ascuns.

    Pe orarul public al unei grupe se pot ascunde doar orele din pachete (opționale, limbi,
    facultative); în „Orarul meu” (`orice=True`) se poate scoate orice oră."""
    rezultat = []
    for a in activitati:
        cat = categorie(a)
        if cat == "tutoriate":
            if cheie(a) in tutoriate_alese:
                rezultat.append(a)
        elif (cat is None and not orice) or cheie(a) not in ascunse:
            rezultat.append(a)
    return rezultat
