"""Normalizarea denumirilor de sali.

Orarul foloseste separatori inconsecventi: `L-507` si `L-508` cu liniuta, dar `L.410` si
`L.506` cu punct; la fel `S-214` vs `S.213`. Verificat pe datele curente: **nicio sala nu
apare in ambele forme**, deci normalizarea nu uneste duplicate azi. O facem oricum pentru ca:

  - da un slug canonic stabil, deci `/sala/L-507` si `/sala/L.507` duc in acelasi loc;
  - OCR-ul (Etapa 5) confunda usor `.` cu `-`, iar fara forma canonica ar inventa sali noi;
  - orarul urmator poate schimba separatorul unei sali, si atunci datele s-ar rupe in doua.

Clasificam si *tipul* locului, pentru ca nu tot ce apare in coloana "sala" e o sala:

    FIZICA   sali in cladirea facultatii (Amf.501, L-507, S.213) -- intra in statistici
    EXTERNA  locatii reale, dar in alta cladire (IMAR, Magurele) -- ocupate, dar nu ale noastre
    VIRTUALA ONLINE, "lab.", string gol -- nu ocupa niciun spatiu fizic
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

__all__ = ["TipSala", "SalaNormalizata", "normalizeaza_sala", "sala_dupa_forma", "desparte_sala_din_coada"]


class TipSala(StrEnum):
    FIZICA = "fizica"
    EXTERNA = "externa"
    VIRTUALA = "virtuala"


#: Prefixele cunoscute si forma lor canonica.
_PREFIXE = {
    "AMF": "Amf",
    "AMFITEATRUL": "Amf",
    "L": "L",
    "LAB": "L",
    "S": "S",
}

#: Denumiri care nu sunt sali fizice ale facultatii.
_VIRTUALE = {"", "online", "lab.", "lab", "-"}

_RE_SALA = re.compile(
    r"^\s*(?P<prefix>[A-Za-z]+)\s*[.\-\s]?\s*(?P<numar>\d{2,4})\s*(?P<suffix>.*?)\s*$"
)
_RE_IMAR = re.compile(r"^\s*IMAR\s*\(\s*sala\s*(?P<numar>\d+)\s*\)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class SalaNormalizata:
    """Rezultatul normalizarii: forma canonica + slug pentru URL + clasificare."""

    nume: str
    slug: str
    tip: TipSala
    #: Textul original, exact cum a aparut in orar.
    raw: str

    @property
    def este_bookabila(self) -> bool:
        """Intra in calculul gradului de ocupare?"""
        return self.tip is TipSala.FIZICA


def _slugify(text: str) -> str:
    text = text.lower()
    for a, b in (("ă", "a"), ("â", "a"), ("î", "i"), ("ș", "s"), ("ț", "t")):
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def normalizeaza_sala(raw: str | None) -> SalaNormalizata:
    """Aduce o denumire de sala la forma canonica.

    >>> normalizeaza_sala("L-507").nume
    'L.507'
    >>> normalizeaza_sala("L.506").nume
    'L.506'
    >>> normalizeaza_sala("S-214").nume
    'S.214'
    >>> normalizeaza_sala("ONLINE").tip
    <TipSala.VIRTUALA: 'virtuala'>
    >>> normalizeaza_sala("L-414 Robotica").nume
    'L.414 Robotica'
    >>> normalizeaza_sala("L.414_Robotica").nume
    'L.414 Robotica'
    """
    original = (raw or "").strip()
    cheie = original.lower()

    if cheie in _VIRTUALE:
        nume = original.upper() if original else "Nespecificat"
        return SalaNormalizata(nume=nume, slug=_slugify(nume), tip=TipSala.VIRTUALA, raw=original)

    if m := _RE_IMAR.match(original):
        nume = f"IMAR {m.group('numar')}"
        return SalaNormalizata(nume=nume, slug=_slugify(nume), tip=TipSala.EXTERNA, raw=original)

    # Locatii externe recunoscute dupa cuvant-cheie.
    if re.search(r"m[ăa]gurele|fizica", cheie):
        nume = re.sub(r"\s+", " ", original).strip()
        return SalaNormalizata(nume=nume, slug=_slugify(nume), tip=TipSala.EXTERNA, raw=original)

    if m := _RE_SALA.match(original):
        prefix_raw = m.group("prefix").upper()
        prefix = _PREFIXE.get(prefix_raw)
        if prefix:
            # `_` si spatiile repetate din lamurire sunt zgomot de scriere: tabelul salilor
            # scrie `L.414_Robotica`, celulele `L.414 Robotica` -- aceeasi sala, acelasi nume.
            suffix = " ".join(m.group("suffix").replace("_", " ").split())
            nume = f"{prefix}.{m.group('numar')}"
            if suffix:
                nume = f"{nume} {suffix}"
            return SalaNormalizata(nume=nume, slug=_slugify(nume), tip=TipSala.FIZICA, raw=original)

    # Nerecunoscut: pastram textul asa cum e, dar nu il numaram ca sala fizica.
    nume = re.sub(r"\s+", " ", original)
    return SalaNormalizata(nume=nume, slug=_slugify(nume), tip=TipSala.EXTERNA, raw=original)


# ---------------------------------------------------------------------------
# Sala recunoscuta dupa forma, fara vocabular
# ---------------------------------------------------------------------------

#: O sala a facultatii: prefix cunoscut + separator + trei cifre (+ o lamurire de un cuvant sau
#: in paranteza: `L-414 Robotica`, `L-509 (iOS)`). Cifrele tolereaza confuziile OCR la fontul
#: asta (`O`/`o` in loc de 0, `l`/`I`/`|` in loc de 1); macar doua trebuie sa fie cifre
#: adevarate, ca un cuvant obisnuit sa nu treaca drept sala.
_RE_FORMA_SALA = re.compile(
    r"^(?P<prefix>amfiteatrul|amf|lab|l|s)\s*[.\-_]?\s*(?P<numar>[0-9oOlI|]{3})"
    r"(?:\s*[\s_]\s*(?P<lamurire>[A-Za-zăâîșțĂÂÎȘȚ]{3,}|\([^()]{1,12}\)))?$",
    re.IGNORECASE,
)
_CIFRE_OCR = str.maketrans({"o": "0", "O": "0", "l": "1", "I": "1", "i": "1", "|": "1"})
#: Locurile din afara facultatii, scrise intreg: `Magurele, lab.`, `Fac.Fizica -Magurele`.
_RE_FORMA_EXTERNA = re.compile(
    # „Fizica” singur e materia, nu locul: locul are mereu „Fac.” sau „Magurele” lângă
    r"^(?:fac\.?\s*fizica(?:\s*-\s*m[ăa]gurele)?|fizica\s*-\s*m[ăa]gurele|m[ăa]gurele(?:\s*,?\s*lab\.?)?)$",
    re.IGNORECASE,
)


def sala_dupa_forma(text: str | None) -> str | None:
    """Numele canonic al salii daca **tot** textul arata a sala, altfel None.

    Nu are nevoie de vocabular: o celula de orar nu contine nimic altceva cu forma
    `Amf.501` / `L-509` / `S.211`. Asa merge citirea si pe o baza goala.

    >>> sala_dupa_forma("Amf.5O3"), sala_dupa_forma("S-2l4"), sala_dupa_forma("Popescu S")
    ('Amf.503', 'S.214', None)
    """
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t:
        return None
    if t.lower() == "online":
        return "ONLINE"
    if m := _RE_IMAR.match(t):
        return normalizeaza_sala(f"IMAR (sala {m.group('numar')})").nume
    if _RE_FORMA_EXTERNA.match(t):
        return t
    m = _RE_FORMA_SALA.match(t)
    if not m or sum(c.isdigit() for c in m.group("numar")) < 2:
        return None
    numar = m.group("numar").translate(_CIFRE_OCR)
    lamurire = m.group("lamurire") or ""
    if lamurire.startswith("("):
        lamurire = ""  # dotarea (`L-509 (iOS)`), nu alta sala
    return normalizeaza_sala(f"{m.group('prefix')}.{numar} {lamurire}".strip()).nume


def desparte_sala_din_coada(text: str, max_cuvinte: int = 3) -> tuple[str, str]:
    """`Boriga R Amf.703` -> (`Boriga R`, `Amf.703`). Fara sala la coada: (text, "").

    Decuparea geometrica lipeste uneori sala de grupul de dinainte (celula ingusta, gol mic).
    Cautam cea mai lunga coada de 1..max_cuvinte cuvinte care are forma de sala.
    """
    cuvinte = text.split()
    for k in range(min(max_cuvinte, len(cuvinte) - 1), 0, -1):
        sala = sala_dupa_forma(" ".join(cuvinte[-k:]))
        if sala:
            return " ".join(cuvinte[:-k]).rstrip(" ,-"), sala
    return text, ""
