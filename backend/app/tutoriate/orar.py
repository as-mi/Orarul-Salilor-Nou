"""Ce știe campania despre orarul semestrului ei: materiile, seriile și grupele țintă, orele
fiecărei grupe. Doar citiri; folosit de poziții, de eligibilitate și de planificare."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import CampanieTutoriate, Grupa, Materie, Ora, OraGrupa, Perioada


@dataclass(frozen=True)
class Serie:
    id_grupa: int
    specializare: str
    an_studiu: int
    numar: str


@dataclass
class MaterieDinOrar:
    id_materie: int
    materie: str
    specializare: str
    an_studiu: int
    serii: set[str] = field(default_factory=set)


def perioada_campaniei(db: Session, c: CampanieTutoriate) -> Perioada | None:
    return db.scalar(select(Perioada).where(Perioada.an_univ == c.an_univ, Perioada.semestru == c.semestru))


def numar_serie(g: Grupa) -> str | None:
    """„Seria 13” → „13”; altfel None."""
    numar = g.nume.rsplit(" ", 1)[-1]
    return numar if g.tip == "serie" and numar.isdigit() else None


class Ierarhie:
    """Grupele anului campaniei, cu urcarea până la serie (memorată)."""

    def __init__(self, db: Session, an_univ: str) -> None:
        self.grupe = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an_univ))}
        self._serie: dict[int, Serie | None] = {}

    def serie(self, id_grupa: int) -> Serie | None:
        if id_grupa not in self._serie:
            g = self.grupe.get(id_grupa)
            rez = None
            if g is not None:
                if (nr := numar_serie(g)) and g.specializare and g.an_studiu:
                    rez = Serie(g.id_grupa, g.specializare, g.an_studiu, nr)
                elif g.parinte is not None:
                    rez = self.serie(g.parinte)
            self._serie[id_grupa] = rez
        return self._serie[id_grupa]

    def grupe_din_serie(self, id_serie: int) -> list[Grupa]:
        """Grupele (nivelul `grupa`) de sub o serie."""
        return sorted(
            (g for g in self.grupe.values() if g.tip == "grupa" and (s := self.serie(g.id_grupa)) and s.id_grupa == id_serie),
            key=lambda g: g.nume,
        )

    def serii(self, specializare: str, an_studiu: int) -> list[Serie]:
        return sorted(
            (s for g in self.grupe.values() if (s := self.serie(g.id_grupa)) and s.id_grupa == g.id_grupa
             and s.specializare == specializare and s.an_studiu == an_studiu),
            key=lambda s: (len(s.numar), s.numar),
        )


def materii_din_orar(db: Session, c: CampanieTutoriate) -> list[MaterieDinOrar]:
    """Materiile din orarul semestrului campaniei, pe specializare și an, cu seriile care le au.
    Orele fără serie (masterul, pachetele nelegate) nu intră."""
    p = perioada_campaniei(db, c)
    if p is None:
        return []
    ier = Ierarhie(db, c.an_univ)
    legaturi: dict[int, list[int]] = defaultdict(list)
    for id_ora, id_grupa in db.execute(
        select(OraGrupa.id_ora, OraGrupa.id_grupa).join(Ora, Ora.id_ora == OraGrupa.id_ora).where(Ora.id_perioada == p.id_perioada)
    ):
        legaturi[id_ora].append(id_grupa)
    gasite: dict[tuple[int, str, int], MaterieDinOrar] = {}
    randuri = db.execute(
        select(Ora.id_ora, Ora.id_grupa, Materie.id_materie, Materie.nume)
        .join(Materie, Materie.id_materie == Ora.id_materie)
        .where(Ora.id_perioada == p.id_perioada)
    )
    for id_ora, id_grupa, id_materie, nume in randuri:
        for gid in (id_grupa, *legaturi.get(id_ora, ())):
            s = ier.serie(gid)
            if s is None:
                continue
            cheie = (id_materie, s.specializare, s.an_studiu)
            m = gasite.setdefault(cheie, MaterieDinOrar(id_materie, nume, s.specializare, s.an_studiu))
            m.serii.add(s.numar)
    return sorted(gasite.values(), key=lambda m: (m.specializare, m.an_studiu, m.materie.lower()))
