"""Ce știe campania despre orarul semestrului ei: materiile, seriile și grupele țintă, orele
fiecărei grupe. Doar citiri; folosit de poziții, de eligibilitate și de planificare.

Orarul unei grupe și al unui cont vin din aceleași funcții ca în restul aplicației
(`public/orar.py`, `public/orar_meu.py`), deci tutoriatele văd exact orarul afișat."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.interogari import perioada_efectiva
from ..db.vocabular import MATERII_IN_ROMANA
from ..domain.tutoriate import domeniu
from ..db.models import CampanieTutoriate, Grupa, Materie, Ora, OraGrupa, Perioada, User


@dataclass(frozen=True)
class Serie:
    id_grupa: int
    #: Specializarea tutoriatelor (INFO-EN → INFO: tutoriatele lor sunt la comun).
    specializare: str
    an_studiu: int
    numar: str
    #: Specializarea din orar (INFO-EN rămâne INFO-EN).
    din_orar: str = ""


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
                    rez = Serie(g.id_grupa, domeniu(g.specializare), g.an_studiu, nr, g.specializare)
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
    Orele fără serie (masterul, pachetele nelegate) nu intră, iar opționalele (materiile ale căror
    ore țin toate de un pachet opțional) nu au tutoriate. Materiile de la INFO-EN intră la INFO,
    sub numele în română (`MATERII_IN_ROMANA`), cu seriile INFO-EN printre seriile țintă."""
    p = perioada_campaniei(db, c)
    if p is None:
        return []
    ier = Ierarhie(db, c.an_univ)
    legaturi: dict[int, list[int]] = defaultdict(list)
    for id_ora, id_grupa in db.execute(
        select(OraGrupa.id_ora, OraGrupa.id_grupa).join(Ora, Ora.id_ora == OraGrupa.id_ora).where(Ora.id_perioada == p.id_perioada)
    ):
        legaturi[id_ora].append(id_grupa)
    dupa_nume = {nume: id_m for id_m, nume in db.execute(select(Materie.id_materie, Materie.nume))}
    gasite: dict[tuple[int, str, int], MaterieDinOrar] = {}
    obligatorii: set[tuple[int, str, int]] = set()
    randuri = db.execute(
        select(Ora.id_ora, Ora.id_grupa, Materie.id_materie, Materie.nume)
        .join(Materie, Materie.id_materie == Ora.id_materie)
        .where(Ora.id_perioada == p.id_perioada)
    )
    for id_ora, id_grupa, id_materie, nume in randuri:
        proprietar = ier.grupe.get(id_grupa)
        optional = proprietar is not None and proprietar.tip == "optional"
        for gid in (id_grupa, *legaturi.get(id_ora, ())):
            s = ier.serie(gid)
            if s is None:
                continue
            id_m, nume_m = id_materie, nume
            if s.din_orar != s.specializare:  # INFO-EN: materia corespunzătoare de la INFO
                nume_m = MATERII_IN_ROMANA.get(nume, nume)
                id_m = dupa_nume.get(nume_m, id_materie)
                nume_m = nume_m if id_m != id_materie or nume_m == nume else nume
            cheie = (id_m, s.specializare, s.an_studiu)
            m = gasite.setdefault(cheie, MaterieDinOrar(id_m, nume_m, s.specializare, s.an_studiu))
            m.serii.add(s.numar)
            if not optional:
                obligatorii.add(cheie)
    return sorted((m for k, m in gasite.items() if k in obligatorii),
                  key=lambda m: (m.specializare, m.an_studiu, m.materie.lower()))


def _fara_tutoriate(activitati: list[dict]) -> list[dict]:
    """Orele care ocupă timpul: fără tutoriate (nu sunt obligatorii și se planifică aici)."""
    return [a for a in activitati if a.get("pentru_tip") != "tutoriat"]


def orarul_grupei(db: Session, p: Perioada, g: Grupa, semigrupa: str | None = None) -> list[dict]:
    """Orarul unei grupe exact ca în aplicație (`/api/orar/grupa/{slug}`): orele ei, ale
    strămoșilor, ale semigrupelor (doar a ei, dacă e dată) și pachetele legate."""
    from ..public.orar import orar_grupa_in  # public/orar importă din pachetul tutoriatelor

    try:
        return _fara_tutoriate(orar_grupa_in(db, p, g.slug, semigrupa)["activitati"])
    except HTTPException:
        return []  # grupa nu e în anul perioadei


def orarul_contului(db: Session, p: Perioada, u: User) -> list[dict]:
    """Orarul unui cont exact ca în „Orarul meu” (`/api/eu/orar`): fără orele scoase, cu cele
    adăugate din alte grupe. Dacă semestrul campaniei nu e cel afișat în aplicație, „Orarul
    meu” nu-l acoperă: atunci orarul grupei contului din semestrul campaniei."""
    from ..public.orar_meu import activitati_vizibile, orarul_meu

    g = db.get(Grupa, u.id_grupa) if u.id_grupa else None
    if g is None:
        return []
    efectiva = perioada_efectiva(db)
    if efectiva is not None and efectiva.id_perioada == p.id_perioada:
        try:
            orar = orarul_meu(db, u)
        except HTTPException:
            return []
        return _fara_tutoriate(activitati_vizibile(orar)) if orar.get("grupa") else []
    return orarul_grupei(db, p, g, u.semigrupa)


def sloturi_ocupate(activitati: list[dict], zile: tuple[str, ...], sloturi: tuple[int, ...], durata: int) -> set[tuple[str, int]]:
    """Sloturile (zi, oră de început) în care se suprapune măcar o activitate."""
    ocupate = set()
    for a in activitati:
        if a["zi"] not in zile:
            continue
        hi, mi = (int(x) for x in a["inceput"].split(":"))
        hs, ms = (int(x) for x in a["sfarsit"].split(":"))
        inceput, sfarsit = hi + mi / 60, hs + ms / 60
        for s in sloturi:
            if inceput < s + durata and s < sfarsit:
                ocupate.add((a["zi"], s))
    return ocupate
