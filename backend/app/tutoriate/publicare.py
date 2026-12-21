"""Previzualizarea unei planificări ajustate de mână și publicarea ei (#32).

`verifica` spune instant conflictele și acoperirea unui set de ședințe; `publica` scrie
rânduri TUTORIAT (cu ID_CAMPANIE și ID_POZITIE) și TUTOR și trece campania în `activ`. O
re-publicare atinge doar tutoriatele campaniei (cele din OCR ale semestrului rămân) și le
actualizează pe loc pe aceeași poziție și același tutor (linkuri, anunțuri, excepții rămân)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import CampanieTutoriate, PozitieTutoriat, Tutor, Tutoriat, TutoriatExceptie
from ..db.vocabular import DURATA_SLOT_TUTORIAT
from . import schema as s
from .campanie import campania, descrie_campanie, schimba_starea_campaniei
from .date import ca_acoperire, incarca_instanta
from .planificare import Instanta, Sedinta, acoperire_pozitie

router = APIRouter()

STARI_PUBLICARE = ("selectie_si_planificare", "activ")


def conflicte(inst: Instanta, sedinte: list[Sedinta]) -> list[s.Conflict]:
    """Încălcările constrângerilor hard ale unui set de ședințe."""
    pozitii = {p.id: p for p in inst.pozitii}
    rez: list[s.Conflict] = []

    def adauga(x: Sedinta, motiv: str) -> None:
        rez.append(s.Conflict(id_pozitie=x.id_pozitie, id_tutor=x.id_tutor, zi=x.zi, slot=x.slot, motiv=motiv))

    tutor_slot = Counter((x.id_tutor, x.zi, x.slot) for x in sedinte)
    poz_slot = Counter((x.id_pozitie, x.zi, x.slot) for x in sedinte)
    for x in sedinte:
        p, t = pozitii.get(x.id_pozitie), inst.tutori.get(x.id_tutor)
        if p is None:
            adauga(x, "poziția nu mai există")
            continue
        if t is None or x.id_tutor not in p.tutori:
            adauga(x, "tutorul nu e alocat pe această poziție")
            continue
        if x.zi not in inst.zile or x.slot not in inst.sloturi:
            adauga(x, "slot în afara grilei")
        if (x.zi, x.slot) in t.nu_pot:
            adauga(x, f"{t.nume} a marcat „Nu pot”")
        if (x.zi, x.slot) in t.ocupat:
            adauga(x, f"{t.nume} are oră în orarul grupei")
        if tutor_slot[(x.id_tutor, x.zi, x.slot)] > 1:
            adauga(x, f"{t.nume} are două ședințe în același timp")
        if poz_slot[(x.id_pozitie, x.zi, x.slot)] > 1:
            adauga(x, f"{p.materie} are două ședințe în același timp")
    numar = Counter(x.id_pozitie for x in sedinte)
    for p in inst.pozitii:
        if numar[p.id] != p.nr_tutoriate and p.tutori:
            rez.append(s.Conflict(id_pozitie=p.id, id_tutor=0, zi="Luni", slot=0,
                                  motiv=f"{p.materie}: {numar[p.id]} ședințe din {p.nr_tutoriate}"))
    return rez


def _sedinte(lista: list[s.SedintaFixata]) -> list[Sedinta]:
    return [Sedinta(x.id_pozitie, x.id_tutor, x.zi, x.slot) for x in lista]


@router.post("/campanie/{id_campanie}/verifica", response_model=s.RezultatVerificare)
def verifica(id_campanie: int, body: s.VerificareMutare, db: Session = Depends(get_db)) -> s.RezultatVerificare:
    inst = incarca_instanta(db, campania(db, id_campanie))
    sedinte = _sedinte(body.sedinte)
    return s.RezultatVerificare(
        conflicte=conflicte(inst, sedinte), acoperire=[ca_acoperire(acoperire_pozitie(p, sedinte)) for p in inst.pozitii],
    )


@router.post("/campanie/{id_campanie}/publica", response_model=s.RezultatPublicare)
def publica(id_campanie: int, body: s.Publicare, db: Session = Depends(get_db)) -> s.RezultatPublicare:
    c = campania(db, id_campanie)
    if c.stare not in STARI_PUBLICARE:
        raise HTTPException(422, "publicarea se face din etapa de selecție și planificare")
    inst = incarca_instanta(db, c)
    sedinte = _sedinte(body.sedinte)
    if not sedinte:
        raise HTTPException(422, "nicio ședință de publicat")
    if probleme := conflicte(inst, sedinte):
        raise HTTPException(422, "planificarea are conflicte: " + "; ".join(sorted({p.motiv for p in probleme})))
    sub = [a for a in (acoperire_pozitie(p, sedinte) for p in inst.pozitii) if a.sub_prag]
    if sub:
        raise HTTPException(422, "materii sub pragul de acoperire, fără excepție aprobată: " + ", ".join(
            f"{a.materie} ({a.procent:g}% din {a.prag}%)" for a in sub))
    n = _scrie_tutoriate(db, c, sedinte)
    if c.stare != "activ":
        schimba_starea_campaniei(db, c, "activ")
    db.commit()
    return s.RezultatPublicare(publicate=n, campanie=descrie_campanie(db, c))


def _scrie_tutoriate(db: Session, c: CampanieTutoriate, sedinte: list[Sedinta]) -> int:
    """Aduce tutoriatele campaniei la ședințele date (fără commit). Un tutoriat cu aceeași poziție
    și același tutor se actualizează pe loc: păstrează linkurile, descrierea, anunțurile și (dacă
    ziua rămâne) anulările și mutările. Cele care nu mai sunt în planificare se șterg."""
    vechi: dict[tuple[int | None, int], list[Tutoriat]] = {}
    for t in db.scalars(select(Tutoriat).where(Tutoriat.id_campanie == c.id_campanie).order_by(Tutoriat.id_tutoriat)):
        for id_user in db.scalars(select(Tutor.id_user).where(Tutor.id_tutoriat == t.id_tutoriat)):
            vechi.setdefault((t.id_pozitie, id_user), []).append(t)
    pozitii = {p.id_pozitie: p for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))}
    inst_nume = {p.id: p.materie for p in incarca_instanta(db, c).pozitii}
    pastrate: set[int] = set()
    acum = datetime.now()
    for x in sorted(sedinte, key=lambda x: (x.id_pozitie, x.zi, x.slot)):
        p = pozitii[x.id_pozitie]
        libere = [t for t in vechi.get((x.id_pozitie, x.id_tutor), []) if t.id_tutoriat not in pastrate]
        # întâi cel din aceeași zi (excepțiile lui rămân valabile)
        t = next((t for t in libere if t.zi_saptamana == x.zi), libere[0] if libere else None)
        if t is None:
            t = Tutoriat(an_univ=c.an_univ, semestru=c.semestru, creat_la=acum, id_campanie=c.id_campanie,
                         id_pozitie=p.id_pozitie, zi_saptamana=x.zi, ora_inceput=time(x.slot), ora_sfarsit=time(x.slot),
                         materie="", specializare=p.specializare, serii=p.serii)
            db.add(t)
            db.flush()
            db.add(Tutor(id_user=x.id_tutor, id_tutoriat=t.id_tutoriat))
        elif t.zi_saptamana != x.zi:
            # altă zi: anulările și mutările vechi nu mai corespund ședințelor
            for e in db.scalars(select(TutoriatExceptie).where(TutoriatExceptie.id_tutoriat == t.id_tutoriat)):
                db.delete(e)
        t.zi_saptamana, t.ora_inceput, t.ora_sfarsit = x.zi, time(x.slot), time(x.slot + DURATA_SLOT_TUTORIAT)
        t.materie, t.specializare, t.serii = inst_nume.get(x.id_pozitie, "?"), p.specializare, p.serii
        pastrate.add(t.id_tutoriat)
    for lista in vechi.values():
        for t in lista:
            if t.id_tutoriat not in pastrate:
                db.delete(t)
                pastrate.add(t.id_tutoriat)
    db.flush()
    return len(sedinte)
