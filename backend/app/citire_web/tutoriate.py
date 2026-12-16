"""Orarul tutoriatelor: aceeași grilă aSc, cu celule albe, câte o pagină pe serie.

Portat din aplicația veche (`ingest/tutoriate.py`, `domain/hierarchy.py::_RE_TUTORIAT`).

O celulă are doar materia și sala, fără profesor. Parserul de orar (făcut pentru
`profesor + materie + sala`) pune materia unui tutoriat unde se nimerește — de obicei la
profesor, fiindcă nu are paranteză de tip. De aceea nu ne bazăm pe câmpurile lui: luăm
grupurile brute din celulă, scoatem ce are formă de sală, iar restul e materia.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..db.models import CitireRand
from ..domain.ierarhie import cod_specializare
from .nume import repara_materie
from .sali import desparte_sala_din_coada, sala_dupa_forma
from .titluri import curata_titlu

__all__ = ["TitluTutoriat", "parse_titlu_tutoriat", "materie_si_sala", "randuri_tutoriate"]

#: „Tutoriat (MATE seria 10)”, „Tutoriat (INFO seriile 13, 14, 15)” (și „serile”, cum scrie uneori).
_RE_TUTORIAT = re.compile(
    r"^Tutoriat\s*\(\s*(?P<spec>[A-Za-z][A-Za-z\s&.\-]*?)\s+seri\w*\s+"
    r"(?P<serii>\d+(?:\s*,\s*\d+)*)\s*\)\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TitluTutoriat:
    specializare: str  # codul, ca la GRUPA.SPECIALIZARE
    serii: tuple[str, ...]  # („13”, „14”, „15”)

    @property
    def text(self) -> str:
        return ",".join(self.serii)


def parse_titlu_tutoriat(titlu: str) -> TitluTutoriat | None:
    """None dacă titlul nu e al unei pagini de tutoriate."""
    t = " ".join(curata_titlu(titlu or "").split())
    m = _RE_TUTORIAT.match(t)
    if not m:
        return None
    serii = tuple(s.strip() for s in m.group("serii").split(",") if s.strip())
    return TitluTutoriat(cod_specializare(m.group("spec")), serii)


def materie_si_sala(brut: list[str], sala_citita: str = "") -> tuple[str, str]:
    """Materia = grupurile brute fără sală; sala = cea citită sau cea găsită după formă."""
    sala = sala_dupa_forma(sala_citita) or sala_citita.strip()
    rest: list[str] = []
    for grup in brut:
        g = " ".join(grup.split())
        if not g:
            continue
        if forma := sala_dupa_forma(g):
            sala = sala or forma
            continue
        g, din_coada = desparte_sala_din_coada(g)
        if din_coada:
            sala = sala or din_coada
        if g:
            rest.append(g)
    return repara_materie(" ".join(rest).strip(" ,-")), sala


def randuri_tutoriate(pagina, fisier: str) -> list[CitireRand]:  # noqa: ANN001  # ocr.PaginaCitita
    """Rândurile unei pagini de tutoriate, pentru coada de verificare (FEL = tutoriat).

    Formațiunea e titlul paginii; o pagină cu titlu neînțeles intră totuși în coadă (adminul o
    poate omite), dar „Aplică” o sare cu avertisment.
    """
    titlu = " ".join(curata_titlu(pagina.titlu or "").split())
    randuri = []
    for a in pagina.activitati:
        materie, sala = materie_si_sala(a.brut, a.sala)
        if not materie:
            continue
        randuri.append(
            CitireRand(
                fel="tutoriat",
                formatiune=titlu[:200],
                zi=a.zi,
                ore=a.ore,
                profesor="",
                materie=materie[:200],
                sala=sala[:80],
                incredere=float(a.incredere),
                # fără vocabular de materii de tutoriat: materia se verifică mereu
                nesigure="materie",
                bbox=",".join(str(v) for v in a.bbox),
                pagina=fisier[:80],
                confirmat=False,
                omis=False,
            )
        )
    return randuri
