"""Normalizarea numelui unei săli și tipul ei (fizică, externă, virtuală)."""
from __future__ import annotations

import re
from dataclasses import dataclass

_PREFIXE = {"AMF": "Amf", "AMFITEATRUL": "Amf", "L": "L", "LAB": "L", "S": "S"}
_VIRTUALE = {"online", "on-line", "virtual", "teams", "zoom", "meet"}
_RE_SALA = re.compile(r"^\s*(?P<prefix>[A-Za-z]+)\s*[.\-\s]?\s*(?P<numar>\d{2,4})\s*(?P<suffix>.*?)\s*$")
_RE_IMAR = re.compile(r"^\s*IMAR\s*\(\s*sala\s*(?P<numar>\d+)\s*\)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class SalaNormalizata:
    nume: str
    tip: str


def normalizeaza_sala(raw: str | None) -> SalaNormalizata | None:
    """„L-507” → L.507 (fizică); „ONLINE” → virtuală; nerecunoscut → externă. Gol → None."""
    original = " ".join((raw or "").split())
    if not original or original in {"-", "—"}:
        return None
    if original.lower() in _VIRTUALE:
        return SalaNormalizata(original.upper(), "virtuala")
    if m := _RE_IMAR.match(original):
        return SalaNormalizata(f"IMAR {m.group('numar')}", "externa")
    if re.search(r"m[ăa]gurele|fizica", original, re.IGNORECASE):
        return SalaNormalizata(original, "externa")
    if (m := _RE_SALA.match(original)) and (prefix := _PREFIXE.get(m.group("prefix").upper())):
        suffix = " ".join(m.group("suffix").replace("_", " ").split())
        nume = f"{prefix}.{m.group('numar')}" + (f" {suffix}" if suffix else "")
        return SalaNormalizata(nume, "fizica")
    return SalaNormalizata(original, "externa")


def categorie_implicita(nume: str, tip: str) -> str:
    """Categoria pentru generator, dedusă din nume când adminul nu a setat-o:
    Amf → amfiteatru, L → laborator, S → seminar; externe și online → extern."""
    if tip != "fizica":
        return "extern"
    n = nume.strip().upper()
    if n.startswith("AMF"):
        return "amfiteatru"
    if n.startswith("L."):
        return "laborator"
    if n.startswith("S."):
        return "seminar"
    return "seminar"


def categorie_pentru_tip(tip_activitate: str | None) -> str:
    """Categoria implicită a unei activități fără sală: cursurile în amfiteatru, laboratoarele
    în laborator, restul în sală de seminar."""
    t = (tip_activitate or "").lower()
    if "curs" in t:
        return "amfiteatru"
    if "lab" in t:
        return "laborator"
    return "seminar"
