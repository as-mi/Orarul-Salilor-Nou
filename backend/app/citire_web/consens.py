"""Consensul unei citiri: aceeași materie, citită în zeci de celule, se scrie peste tot la fel.

Fontul face confuzii constante (I/l, O/0, majuscule), dar nu în toate celulele: `OptDezvAplWeb`
apare o dată corect și de patru ori ca `OptDezvApIWeb`. Majoritatea simplă ar alege greșit, așa
că decide **contextul**: literele vecine ale fiecărei variante, așa cum apar în *celelalte*
materii ale aceleiași citiri. `plW` mai apare (în `OptDezvAplWeb Django`), `pIW` nu — deci
`l`. Abia la egalitate contează de câte ori a fost citită fiecare variantă.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable


__all__ = ["repara_romane", "variante_canonice"]

#: Un număr roman scris cu I și l amestecate: `Algebra IlI`, `Algebra Il`.
_RE_ROMAN = re.compile(r"(?<!\S)(?=[IVXl]*l)(?=[IVXl]*I|l{2,})[IVXl]{2,4}(?!\S)")


def repara_romane(text: str) -> str:
    """`Algebra IlI` -> `Algebra III`; nu atinge cuvintele obișnuite."""
    return _RE_ROMAN.sub(lambda m: m.group(0).replace("l", "I"), text)


#: Doar confuziile fontului; majusculele rămân cum sunt (`UtilizareaSO` nu e `UtilizareasO`).
_CONFUZII = str.maketrans({"I": "l", "1": "l", "|": "l", "0": "O"})
#: Forme nefirești în prescurtările camelCase: `I` mare între minusculă și majusculă
#: (`ApIWeb`, de fapt `AplWeb`) și `l` după majusculă, la capăt de cuvânt (`SistAl`, de fapt `SistAI`).
_NEFIRESC = (re.compile(r"[a-z]I[A-Z]"), re.compile(r"[A-Z]l(?![a-z])"))


def _cheie(text: str) -> str:
    return " ".join(text.split()).translate(_CONFUZII)


def _nefiresc(text: str) -> int:
    return sum(len(r.findall(text)) for r in _NEFIRESC)


def _trigrame(text: str) -> list[str]:
    t = f"^{text}$"
    return [t[i : i + 3] for i in range(len(t) - 2)]


def variante_canonice(valori: Iterable[str]) -> dict[str, str]:
    """Pentru fiecare variantă care trebuie schimbată: forma aleasă. Restul lipsesc din dicționar."""
    numarate = Counter(v for v in valori if v)
    grupuri: dict[str, list[str]] = defaultdict(list)
    for v in numarate:
        grupuri[_cheie(v)].append(v)
    # trigramele fiecărei chei, ca să le putem scoate pe cele ale grupului însuși
    corpus: Counter[str] = Counter()
    pe_grup: dict[str, Counter[str]] = {}
    for k, variante in grupuri.items():
        c: Counter[str] = Counter()
        for v in variante:
            for t in _trigrame(v):
                c[t] += numarate[v]
        pe_grup[k] = c
        corpus.update(c)

    schimbari: dict[str, str] = {}
    for k, variante in grupuri.items():
        if len(variante) < 2:
            continue
        restul = corpus - pe_grup[k]

        aleasa = max(
            variante, key=lambda v, r=restul: (-_nefiresc(v), sum(r[t] for t in _trigrame(v)), numarate[v], v)
        )
        schimbari.update({v: aleasa for v in variante if v != aleasa})
    return schimbari
