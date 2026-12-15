"""Numele unei formațiuni (titlul paginii de orar) → locul ei în ierarhie.

- „INFO Grupa 144”: specializare INFO, seria 14, grupa 144, anul de studiu 1;
- „INFO Master 410 (SAL - ...)”: grupă de master direct sub specializare, fără serie;
  4xx = anul 1, 5xx = anul 2;
- orice altceva: pachet (optionale, facultative, limbi străine), nod `optional` fără părinte,
  legat de formațiunile țintă.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..db.vocabular import SEMIGRUPE
from .slug import fara_diacritice

_RE_GRUPA = re.compile(r"^(?P<spec>[A-Za-zĂÂÎȘȚăâîșț.\- ]+?)\s+Grupa\s+(?P<nr>\d{3})$", re.IGNORECASE)
_RE_MASTER = re.compile(
    r"^(?P<spec>[A-Za-zĂÂÎȘȚăâîșț.\- ]+?)\s+Master\s+(?P<nr>[45]\d{2})\s*(?:\((?P<det>.*)\))?$",
    re.IGNORECASE,
)
_ROMANE = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}


def cod_specializare(text: str) -> str:
    """„MATE APL.” → MATE-APL, „Mate-Info” → MATE-INFO (maxim 16 caractere)."""
    curat = fara_diacritice(text).upper().replace(".", " ")
    return "-".join(re.split(r"[\s\-]+", curat.strip()))[:16]


@dataclass(frozen=True)
class Formatiune:
    """Ce reprezintă un nume de formațiune din CSV."""

    raw: str
    fel: str  # "grupa", "master" sau "pachet"
    specializare: str | None = None
    serie: str | None = None  # „14”
    grupa: str | None = None  # „144”
    an_studiu: int | None = None
    detaliu: str = ""  # la master: „SAL - Security and Applied Logic”
    #: La pachete: ținte deduse din titlu (vezi `tinte_din_titlu`).
    tinte: tuple[str, ...] = field(default=())

    @property
    def e_pachet(self) -> bool:
        return self.fel == "pachet"


def parse_formatiune(text: str) -> Formatiune:
    raw = " ".join((text or "").split())
    if m := _RE_GRUPA.match(raw):
        nr = m.group("nr")
        return Formatiune(
            raw=raw,
            fel="grupa",
            specializare=cod_specializare(m.group("spec")),
            serie=nr[:2],
            grupa=nr,
            an_studiu=int(nr[0]),
        )
    if m := _RE_MASTER.match(raw):
        nr = m.group("nr")
        return Formatiune(
            raw=raw,
            fel="master",
            specializare=cod_specializare(m.group("spec")),
            grupa=nr,
            an_studiu=1 if nr[0] == "4" else 2,
            detaliu=(m.group("det") or "").strip(),
        )
    return Formatiune(raw=raw, fel="pachet")


def normalizeaza_semigrupa(text: str | None) -> str | None:
    """„Gr_1”, „gr 1”, „Gr1”, „1” → „Gr_1”. None dacă e gol; ValueError dacă e invalid."""
    t = (text or "").strip()
    if not t:
        return None
    m = re.fullmatch(r"(?:gr)?[\s_.-]*([1-4])", t, re.IGNORECASE)
    if not m:
        raise ValueError(f"semigrupa trebuie să fie una din {', '.join(SEMIGRUPE)}, nu „{t}”")
    return f"Gr_{m.group(1)}"


# ── ținte pentru pachete ───────────────────────────────────────────────────────────────────
# O țintă e un text scurt pe care importul îl rezolvă la noduri:
#   „144”         grupa 144          „seria 14” / „14”   seria 14
#   „INFO”        specializarea      „INFO an 2”         seriile INFO din anul 2
#   „INFO master an 1”  grupele de master INFO din anul 1


def _an_din_text(text: str) -> int | None:
    m = re.search(r"\ban(?:ul)?\s+(?P<an>[IV]+|\d)\b", text, re.IGNORECASE)
    if not m:
        return None
    v = m.group("an").upper()
    return int(v) if v.isdigit() else _ROMANE.get(v)


def _aliasuri(specializari: set[str]) -> list[tuple[str, str]]:
    """(text de căutat, cod), cele mai lungi întâi, ca „MATE INFO” să nu fie citit „MATE”."""
    perechi = set()
    for cod in specializari:
        perechi.add((cod.replace("-", " "), cod))
        if cod.endswith("-APL"):
            perechi.add((cod[:-4].replace("-", " ") + " APLICATE", cod))
    return sorted(perechi, key=lambda p: -len(p[0]))


def tinte_din_titlu(titlu: str, specializari: set[str]) -> tuple[str, ...]:
    """Ținte deduse din titlul unui pachet, folosind specializările cunoscute din CSV.

    „Optionale an II - MATE-INFO” → („MATE-INFO an 2”,);
    „Facultative an I (Mate, Info, CTI)” → („MATE an 1”, „INFO an 1”, „CTI an 1”);
    „INFO Seriile 33,34,35: ...” → („seria 33”, „seria 34”, „seria 35”);
    „Optionale an I Master INFO” → („INFO master an 1”,).
    Fără an sau fără specializare numită → ()."""
    if m := re.search(r"Seri(?:i|il)?le\s+(?P<s>[\d,\s]+)", titlu, re.IGNORECASE):
        return tuple(f"seria {s.strip()}" for s in m.group("s").split(",") if s.strip())
    an = _an_din_text(titlu)
    if an is None:
        return ()
    master = re.search(r"\bmaster\b", titlu, re.IGNORECASE) is not None
    # separatorii de listă despart cuvintele („Mate, Info” = MATE și INFO); cratima și punctul
    # nu („Mate-Info” = MATE-INFO, „Mate Apl.” = MATE-APL)
    text = fara_diacritice(titlu).upper()
    text = re.sub(r"[,;()/:|]+", " | ", text)
    text = " " + re.sub(r"[^A-Z0-9|]+", " ", text) + " "
    gasite: list[str] = []
    for alias, cod in _aliasuri(specializari):
        cheie = f" {alias} "
        if cheie in text:
            text = text.replace(cheie, " ")
            if cod not in gasite:
                gasite.append(cod)
    if not gasite:
        # fără specializare numită nu ghicim: mai bine un avertisment decât un pachet
        # arătat tuturor studenților din an
        return ()
    sufix = f"master an {an}" if master else f"an {an}"
    return tuple(f"{cod} {sufix}" for cod in gasite)
