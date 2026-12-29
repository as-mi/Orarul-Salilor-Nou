"""Previzualizarea unei planificări ajustate de mână și publicarea ei (#32).

`verifica` spune instant conflictele, acoperirea și variantele de rezervă ale unui set de
ședințe; `publica` scrie un rând TUTORIAT (cu ID_CAMPANIE, ID_POZITIE și tipul sălii) pe tutoriat,
cu rândurile TUTOR ale tutorilor lui, și trece campania în `activ`. O re-publicare atinge doar
tutoriatele campaniei (cele din OCR ale semestrului rămân) și le actualizează pe loc pe aceeași
poziție și un tutor comun (linkuri, anunțuri, excepții rămân)."""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import CampanieTutoriate, PozitieTutoriat, Tutor, Tutoriat, TutoriatExceptie
from ..db.vocabular import DURATA_SLOT_TUTORIAT
from . import schema as s
from .campanie import Sesiune, campania, descrie_campanie, schimba_starea_campaniei
from .date import ca_acoperire, ca_tutoriate, incarca_instanta
from .planificare import Acoperire, Instanta, Sedinta, acoperire_pozitie, tip_sala, tutoriate
from .rezerve import sloturi_fara_sala

router = APIRouter()

STARI_PUBLICARE = ("selectie_si_planificare", "activ")


def conflicte(inst: Instanta, sedinte: list[Sedinta]) -> list[s.Conflict]:
    """Încălcările constrângerilor hard ale unui set de ședințe."""
    pozitii = {p.id: p for p in inst.pozitii}
    rez: list[s.Conflict] = []

    def adauga(x: Sedinta, motiv: str) -> None:
        rez.append(s.Conflict(id_pozitie=x.id_pozitie, id_tutor=x.id_tutor, zi=x.zi, slot=x.slot, motiv=motiv))

    # un tutor într-un singur tutoriat în fiecare oră (10–12 și 11–13 se suprapun)
    tutor_ora = Counter((x.id_tutor, x.zi, h) for x in sedinte for h in inst.ore(x.slot))
    grupuri = tutoriate(sedinte)
    for x in sedinte:
        p, t = pozitii.get(x.id_pozitie), inst.tutori.get(x.id_tutor)
        if p is None:
            adauga(x, "poziția nu mai există")
            continue
        if t is None or x.id_tutor not in p.tutori:
            adauga(x, "tutorul nu e candidat pe această poziție")
            continue
        if x.zi not in inst.zile or x.slot not in inst.sloturi:
            adauga(x, "slot în afara grilei")
        if (x.zi, x.slot) in t.nu_pot:
            adauga(x, f"{t.nume} a marcat „Nu pot”")
        if (x.zi, x.slot) in t.ocupat:
            adauga(x, f"{t.nume} are oră în orarul grupei")
        if any(tutor_ora[(x.id_tutor, x.zi, h)] > 1 for h in inst.ore(x.slot)):
            adauga(x, f"{t.nume} are două ședințe care se suprapun")
        if len(grupuri.get((x.id_pozitie, x.zi, x.slot), [])) > inst.max_tutori:
            adauga(x, f"{p.materie}: mai mult de {inst.max_tutori} tutori la același tutoriat")
    for (zi, slot), motiv in sloturi_fara_sala(inst, sedinte):
        rez.append(s.Conflict(id_pozitie=0, id_tutor=0, zi=zi, slot=slot, motiv=f"{zi} {slot}:00: {motiv}"))
    numar = Counter(pid for (pid, _, _) in grupuri)
    for p in inst.pozitii:
        if numar[p.id] > p.nr_tutoriate:
            rez.append(s.Conflict(id_pozitie=p.id, id_tutor=0, zi="Luni", slot=0,
                                  motiv=f"{p.materie}: {numar[p.id]} tutoriate din {p.nr_tutoriate}"))
    return rez


def acoperirile(inst: Instanta, sedinte: list[Sedinta]) -> list[Acoperire]:
    """Acoperirea pe materie; o materie fără candidați sau cu mai puține tutoriate decât s-au
    deschis rămâne de gestionat manual (se publică doar cu confirmare)."""
    numar = Counter(pid for (pid, _, _) in tutoriate(sedinte))
    rez = []
    for p in inst.pozitii:
        a = acoperire_pozitie(p, sedinte)
        if not p.tutori:
            a = replace(a, motiv="fără candidați")
        elif numar[p.id] < p.nr_tutoriate:
            a = replace(a, motiv=f"{numar[p.id]} tutoriate din {p.nr_tutoriate}")
        rez.append(a)
    return rez


def de_confirmat(acoperiri: list[Acoperire]) -> list[str]:
    """Ce trebuie confirmat la publicare: câte un rând pe materie de gestionat manual."""
    rez = []
    for a in acoperiri:
        if not a.de_gestionat:
            continue
        detalii = [a.motiv] if a.motiv else []
        if a.grupe_neacoperite:
            detalii.append("fără tutoriat: " + ", ".join(a.grupe_neacoperite))
        rez.append(f"{a.materie} ({'; '.join(detalii)})")
    return rez


def _sedinte(lista: list[s.SedintaFixata]) -> list[Sedinta]:
    return [Sedinta(x.id_pozitie, x.id_tutor, x.zi, x.slot) for x in lista]


@router.post("/campanie/{id_campanie}/verifica", response_model=s.RezultatVerificare)
def verifica(id_campanie: int, body: s.VerificareMutare, db: Session = Depends(get_db)) -> s.RezultatVerificare:
    inst = incarca_instanta(db, campania(db, id_campanie))
    sedinte = _sedinte(body.sedinte)
    acoperiri = acoperirile(inst, sedinte)
    return s.RezultatVerificare(
        conflicte=conflicte(inst, sedinte), acoperire=[ca_acoperire(a) for a in acoperiri],
        tutoriate=ca_tutoriate(inst, sedinte), de_confirmat=de_confirmat(acoperiri),
    )


@router.post("/campanie/{id_campanie}/publica", response_model=s.RezultatPublicare)
def publica(id_campanie: int, body: s.Publicare, sesiune: Sesiune, db: Session = Depends(get_db)) -> s.RezultatPublicare:
    c = campania(db, id_campanie)
    if c.stare not in STARI_PUBLICARE:
        raise HTTPException(422, "publicarea se face din etapa de selecție și planificare")
    inst = incarca_instanta(db, c)
    sedinte = _sedinte(body.sedinte)
    if not sedinte:
        raise HTTPException(422, "nicio ședință de publicat")
    if probleme := conflicte(inst, sedinte):
        raise HTTPException(422, "planificarea are conflicte: " + "; ".join(sorted({p.motiv for p in probleme})))
    ramase = de_confirmat(acoperirile(inst, sedinte))
    if ramase and not body.confirm_de_gestionat:
        raise HTTPException(422, f"{len(ramase)} materii rămân de gestionat manual: {'; '.join(ramase)}. "
                                 "Confirmă explicit publicarea așa.")
    c.confirmare_publicare = json.dumps(ramase, ensure_ascii=False) if ramase else None
    c.confirmat_de = (sesiune.get("nume") or sesiune.get("email") or "responsabil")[:120] if ramase else None
    c.confirmat_la = datetime.now() if ramase else None
    n = _scrie_tutoriate(db, c, inst, sedinte)
    if c.stare != "activ":
        schimba_starea_campaniei(db, c, "activ")
    db.commit()
    return s.RezultatPublicare(publicate=n, campanie=descrie_campanie(db, c))


def _scrie_tutoriate(db: Session, c: CampanieTutoriate, inst: Instanta, sedinte: list[Sedinta]) -> int:
    """Aduce tutoriatele campaniei la ședințele date (fără commit): un rând TUTORIAT pe tutoriat,
    cu câte un rând TUTOR pentru fiecare tutor. Un tutoriat vechi al aceleiași poziții, cu măcar un
    tutor comun, se actualizează pe loc: păstrează linkurile, descrierea, anunțurile și (dacă ziua
    rămâne) anulările și mutările. Cele care nu mai sunt în planificare se șterg."""
    vechi: list[tuple[Tutoriat, set[int]]] = [
        (t, set(db.scalars(select(Tutor.id_user).where(Tutor.id_tutoriat == t.id_tutoriat))))
        for t in db.scalars(select(Tutoriat).where(Tutoriat.id_campanie == c.id_campanie).order_by(Tutoriat.id_tutoriat))
    ]
    pozitii = {p.id_pozitie: p for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))}
    din_inst = {p.id: p for p in inst.pozitii}
    pastrate: set[int] = set()
    acum = datetime.now()
    grupuri = tutoriate(sedinte)
    for (pid, zi, slot), ids in sorted(grupuri.items()):
        p = pozitii[pid]
        libere = [(t, us) for t, us in vechi if t.id_pozitie == pid and t.id_tutoriat not in pastrate and us & set(ids)]
        # întâi cel din aceeași zi (excepțiile lui rămân valabile)
        gasit = next((tu for tu in libere if tu[0].zi_saptamana == zi), libere[0] if libere else None)
        if gasit is None:
            t = Tutoriat(an_univ=c.an_univ, semestru=c.semestru, creat_la=acum, id_campanie=c.id_campanie,
                         id_pozitie=pid, zi_saptamana=zi, ora_inceput=time(slot), ora_sfarsit=time(slot),
                         materie="", specializare=p.specializare, serii=p.serii)
            db.add(t)
            db.flush()
            existenti: set[int] = set()
        else:
            t, existenti = gasit
            if t.zi_saptamana != zi:
                # altă zi: anulările și mutările vechi nu mai corespund ședințelor
                for e in db.scalars(select(TutoriatExceptie).where(TutoriatExceptie.id_tutoriat == t.id_tutoriat)):
                    db.delete(e)
        for id_user in existenti - set(ids):
            db.execute(delete(Tutor).where(Tutor.id_tutoriat == t.id_tutoriat, Tutor.id_user == id_user))
        db.add_all(Tutor(id_user=u, id_tutoriat=t.id_tutoriat) for u in ids if u not in existenti)
        t.zi_saptamana, t.ora_inceput, t.ora_sfarsit = zi, time(slot), time(slot + DURATA_SLOT_TUTORIAT)
        poz = din_inst.get(pid)
        t.materie, t.specializare, t.serii = poz.materie if poz else "?", p.specializare, p.serii
        t.tip_sala = tip_sala(poz, ids)
        pastrate.add(t.id_tutoriat)
    for t, _ in vechi:
        if t.id_tutoriat not in pastrate:
            db.delete(t)
    db.flush()
    return len(grupuri)
