"""Sălile libere în fiecare slot al grilei tutoriatelor, pentru constrângerea „există o sală”.

O sală e liberă într-un slot dacă e fizică, neblocată și nu are nicio oră a semestrului care se
suprapune cu intervalul, în nicio săptămână (un tutoriat e săptămânal), și niciun tutoriat cu
sală din afara campaniei. Contează doar sălile de seminar și laboratoarele (amfiteatrele și
laboratoarele specializate nu se dau pentru tutoriate). Sălile nu se alocă aici: de asta se
ocupă comisia de orare."""
from __future__ import annotations

from datetime import time

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db.models import CampanieTutoriate, Ora, Perioada, Sala, Tutoriat
from ..db.vocabular import DURATA_SLOT_TUTORIAT, SLOTURI_TUTORIAT, ZILE_GENERATOR
from ..domain.sali import categorie_implicita
from .planificare import Sali, Slot


def _categorie(s: Sala) -> str:
    return s.categorie or categorie_implicita(s.nume, s.tip)


def _ocupate(randuri, slot: int) -> set[int]:
    a, b = time(slot), time(slot + DURATA_SLOT_TUTORIAT)
    return {sala for zi_r, inceput, sfarsit, sala in randuri if inceput < b and sfarsit > a}


def sali_libere(db: Session, p: Perioada | None, c: CampanieTutoriate) -> dict[Slot, Sali] | None:
    """Pe slot: câte săli de seminar și câte laboratoare sunt libere. None = baza nu are săli de
    seminar sau laboratoare (atunci planificarea nu poate verifica sălile)."""
    sali = [s for s in db.scalars(select(Sala).where(Sala.tip == "fizica", Sala.blocata.is_(False)))
            if _categorie(s) in ("seminar", "laborator")]
    if not sali:
        return None
    laboratoare = {s.id_sala for s in sali if _categorie(s) == "laborator"}
    seminar = {s.id_sala for s in sali} - laboratoare
    ore = list(db.execute(
        select(Ora.zi_saptamana, Ora.ora_inceput, Ora.ora_sfarsit, Ora.id_sala)
        .where(Ora.id_perioada == p.id_perioada, Ora.id_sala.isnot(None))
    )) if p is not None else []
    ore += list(db.execute(
        select(Tutoriat.zi_saptamana, Tutoriat.ora_inceput, Tutoriat.ora_sfarsit, Tutoriat.id_sala).where(
            Tutoriat.an_univ == c.an_univ, Tutoriat.semestru == c.semestru, Tutoriat.id_sala.isnot(None),
            or_(Tutoriat.id_campanie.is_(None), Tutoriat.id_campanie != c.id_campanie),
        )
    ))
    rez: dict[Slot, Sali] = {}
    for zi in ZILE_GENERATOR:
        ale_zilei = [r for r in ore if r[0] == zi]
        for slot in SLOTURI_TUTORIAT:
            ocupate = _ocupate(ale_zilei, slot)
            rez[(zi, slot)] = Sali(len(seminar - ocupate), len(laboratoare - ocupate))
    return rez
