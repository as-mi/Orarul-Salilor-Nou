"""Ce temă se vede într-o zi: rezolvarea comună rutei publice și previzualizării din panou.

O temă acoperă ziua dacă ziua cade în [DE_LA, PANA_LA]; cu ANUAL contează doar luna și ziua, iar
perioada poate trece peste anul nou (29.11 → 07.01). Pe fiecare zonă câștigă tema activă cu
perioada cea mai scurtă (cea mai specifică); la egalitate, cea editată mai recent.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db.models import FisierInterfata, TemaInterfata
from .db.vocabular import ZONE_TEMA


def _luna_zi(z: date) -> tuple[int, int]:
    return (z.month, z.day)


def acopera(de_la: date, pana_la: date, anual: bool, zi: date) -> bool:
    if not anual:
        return de_la <= zi <= pana_la
    a, b, x = _luna_zi(de_la), _luna_zi(pana_la), _luna_zi(zi)
    return a <= x <= b if a <= b else (x >= a or x <= b)


def durata_zile(de_la: date, pana_la: date, anual: bool) -> int:
    """Lungimea perioadei, pentru „câștigă cea mai scurtă”. Anual: măsurată într-un an bisect."""
    if not anual:
        return (pana_la - de_la).days
    a = date(2000, de_la.month, de_la.day)
    b = date(2000, pana_la.month, pana_la.day)
    if b < a:
        b = date(2001, pana_la.month, min(pana_la.day, 28 if pana_la.month == 2 else pana_la.day))
    return (b - a).days


def url_fisier(f: FisierInterfata) -> str:
    # versiunea în URL: conținutul de la o adresă nu se schimbă, deci se poate ține în cache oricât
    return f"/api/interfata/fisier/{f.id}?v={f.sha256[:12]}"


def descrie_public(t: TemaInterfata, f: FisierInterfata | None) -> dict[str, Any]:
    """Ce trebuie frontendului ca să deseneze tema; fără detaliile de administrare."""
    return {
        "id": t.id,
        "nume": t.nume,
        "zona": t.zona,
        "sursa": t.sursa,
        "cheie_predefinita": t.cheie_predefinita,
        "imagine": {"url": url_fisier(f), "latime": f.latime, "inaltime": f.inaltime} if f else None,
        "text": t.text,
        "link": t.link,
        "miscare": t.miscare,
        "directie": t.directie,
        "durata_s": t.durata_s,
        "inaltime_px": t.inaltime_px,
        "estompare": t.estompare,
    }


def teme_pe_zi(db: Session, zi: date) -> dict[str, dict[str, Any] | None]:
    """Pentru fiecare zonă, tema care se vede în ziua dată (None = aspectul implicit)."""
    rows = db.execute(
        select(TemaInterfata, FisierInterfata)
        .outerjoin(FisierInterfata, FisierInterfata.id == TemaInterfata.id_fisier)
        .where(TemaInterfata.activa.is_(True))
    ).all()
    rezultat: dict[str, dict[str, Any] | None] = {}
    for zona in ZONE_TEMA:
        candidati = [
            (t, f)
            for t, f in rows
            if t.zona == zona
            and acopera(t.de_la, t.pana_la, t.anual, zi)
            # o temă cu imagine a cărei imagine a fost ștearsă nu mai are ce arăta
            and (t.sursa == "predefinit" or f is not None)
        ]
        candidati.sort(key=lambda tf: (durata_zile(tf[0].de_la, tf[0].pana_la, tf[0].anual), -tf[0].actualizat_la.timestamp(), -tf[0].id))
        rezultat[zona] = descrie_public(*candidati[0]) if candidati else None
    return rezultat
