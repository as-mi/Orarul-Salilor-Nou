"""Aplicarea unui plan de import: o singură tranzacție care înlocuiește orarul unui semestru.

Pașii: găsește sau creează PERIOADA, șterge orele ei (ORA_GRUPA cade în cascadă), completează
nomenclatoarele, construiește arborele de GRUPA pentru anul ales, inserează ORA și ORA_GRUPA,
curăță nodurile rămase fără nicio legătură și notează importul în SURSA_ORAR."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select, union
from sqlalchemy.orm import Session

from ..db.models import (
    Activitate, ActivitateGrupa, CerintaGrupa, CerintaPlan, Grupa, Materie, Ora, OraGrupa, OraProfesor, Perioada, Profesor, Sala, SursaOrar, User,
)
from ..domain.coprofesori import separa_nume
from ..domain.slug import slug_unic, slugify
from .csv_orar import CheieNod, PlanImport


@dataclass
class RezultatImport:
    id_perioada: int
    ore_sterse: int
    ore_inserate: int
    legaturi: int
    noduri_create: int
    noduri_sterse: int
    profesori_noi: int
    sali_noi: int
    materii_noi: int


class ImportRefuzat(ValueError):
    pass


def perioada(db: Session, an: str, semestru: int, *, creeaza: bool) -> Perioada | None:
    p = db.scalar(select(Perioada).where(Perioada.an_univ == an, Perioada.semestru == semestru))
    if p is None and creeaza:
        p = Perioada(an_univ=an, semestru=semestru, implicita=False)
        db.add(p)
        db.flush()
    return p


def _nomenclatoare(db: Session, plan: PlanImport) -> tuple[dict, dict, dict, tuple[int, int, int]]:
    profesori = {p.nume: p for p in db.scalars(select(Profesor))}
    sali = {s.nume: s for s in db.scalars(select(Sala))}
    materii = {m.slug: m for m in db.scalars(select(Materie))}
    slug_prof = {p.slug for p in profesori.values()}
    slug_sala = {s.slug for s in sali.values()}
    noi = [0, 0, 0]
    for r in plan.randuri:
        # „A / B” = mai mulți profesori; fiecare e o persoană separată în nomenclator
        nume_profi = separa_nume(r.profesor)
        for nume, _sapt in nume_profi:
            p = profesori.get(nume)
            if p is None:
                slug = slug_unic(nume, slug_prof.__contains__, 140)
                slug_prof.add(slug)
                p = profesori[nume] = Profesor(nume=nume, slug=slug)
                db.add(p)
                noi[0] += 1
            if r.titlu_profesor and len(nume_profi) == 1:
                p.titlu = r.titlu_profesor
        if r.sala:
            s = sali.get(r.sala.nume)
            if s is None:
                slug = slug_unic(r.sala.nume, slug_sala.__contains__, 90)
                slug_sala.add(slug)
                s = sali[r.sala.nume] = Sala(nume=r.sala.nume, slug=slug, tip=r.sala.tip, blocata=False)
                db.add(s)
                noi[1] += 1
            if r.nr_locuri is not None:
                s.nr_locuri = r.nr_locuri
        slug = slugify(r.materie)[:180]
        m = materii.get(slug)
        if m is None:
            m = materii[slug] = Materie(nume=r.materie, slug=slug)
            db.add(m)
            noi[2] += 1
        for camp, valoare in r.meta_materie.items():
            setattr(m, camp, valoare)
    db.flush()
    return profesori, sali, materii, (noi[0], noi[1], noi[2])


def _arbore(db: Session, plan: PlanImport, an: str) -> tuple[dict[CheieNod, int], int]:
    """Nodurile planului → ID_GRUPA, refolosind nodurile existente ale anului."""
    existente = list(db.scalars(select(Grupa).where(Grupa.an_universitar == an)))
    dupa_loc = {(g.tip, g.parinte, g.nume): g for g in existente}
    sluguri = {g.slug for g in existente}
    ids: dict[CheieNod, int] = {}
    create = 0

    def asigura(cheie: CheieNod) -> int:
        nonlocal create
        if cheie in ids:
            return ids[cheie]
        nod = plan.noduri[cheie]
        id_parinte = asigura(nod.parinte) if nod.parinte else None
        g = dupa_loc.get((nod.tip, id_parinte, nod.nume))
        if g is None:
            slug = slug_unic(nod.slug_baza, sluguri.__contains__, 180)
            sluguri.add(slug)
            g = Grupa(
                parinte=id_parinte, nume=nod.nume, an_universitar=an, tip=nod.tip, slug=slug,
                specializare=nod.specializare, an_studiu=nod.an_studiu,
            )
            db.add(g)
            db.flush()
            dupa_loc[(nod.tip, id_parinte, nod.nume)] = g
            create += 1
        else:
            g.specializare, g.an_studiu = nod.specializare, nod.an_studiu
        ids[cheie] = g.id_grupa
        return g.id_grupa

    for cheie in plan.noduri:
        asigura(cheie)
    return ids, create


def curata_noduri(db: Session, an: str, pastreaza: set[int] | frozenset[int] = frozenset()) -> int:
    """Șterge nodurile anului care nu mai au ore, legături, conturi sau copii.

    Nodurile din fișierul importat (`pastreaza`) rămân chiar fără ore proprii: o grupă ale cărei
    ore sunt toate ale seriei există totuși, iar studenții trebuie să o poată alege."""
    total = 0
    while True:
        folosite = union(
            select(Ora.id_grupa),
            select(OraGrupa.id_grupa),
            select(User.id_grupa).where(User.id_grupa.isnot(None)),
            select(Grupa.parinte).where(Grupa.parinte.isnot(None)),
            # nodurile folosite de generator (campanii create fără orar publicat)
            select(Activitate.id_grupa),
            select(ActivitateGrupa.id_grupa),
            select(CerintaPlan.id_formatiune),
            select(CerintaGrupa.id_grupa),
        )
        rezultat = db.execute(
            delete(Grupa)
            .where(
                Grupa.an_universitar == an,
                Grupa.id_grupa.not_in(folosite),
                Grupa.id_grupa.not_in(pastreaza or {-1}),
            )
            .execution_options(synchronize_session="fetch")
        )
        if not rezultat.rowcount:
            return total
        total += rezultat.rowcount


def aplica(
    db: Session, plan: PlanImport, an: str, semestru: int, nume_fisier: str, amprenta: str,
    *, fel: str = "csv",
) -> RezultatImport:
    """Înlocuiește orarul (an, semestru). Apelantul face commit; la excepție, rollback.

    `fel` e sursa în SURSA_ORAR: „csv” pentru un fișier încărcat, „web” pentru o citire de pe
    site-ul FMI."""
    if not plan.valid:
        raise ImportRefuzat("fișierul are erori; corectează-le și verifică din nou")
    if not plan.activitati:
        raise ImportRefuzat("fișierul nu conține nicio activitate")

    p = perioada(db, an, semestru, creeaza=True)
    assert p is not None
    sterse = db.execute(
        delete(Ora).where(Ora.id_perioada == p.id_perioada).execution_options(synchronize_session="fetch")
    ).rowcount or 0
    # SQLite nu aplică ON DELETE CASCADE la DELETE în masă fără PRAGMA; o facem explicit
    db.execute(
        delete(OraGrupa)
        .where(OraGrupa.id_ora.not_in(select(Ora.id_ora)))
        .execution_options(synchronize_session="fetch")
    )
    db.execute(
        delete(OraProfesor)
        .where(OraProfesor.id_ora.not_in(select(Ora.id_ora)))
        .execution_options(synchronize_session="fetch")
    )

    profesori, sali, materii, (prof_noi, sali_noi, materii_noi) = _nomenclatoare(db, plan)
    ids, create = _arbore(db, plan, an)

    sursa = nume_fisier[:48]
    ore: list[tuple[Ora, list[CheieNod]]] = []
    coprofi: list[tuple[Ora, list[tuple[str, str | None]]]] = []
    for act in plan.activitati:
        r = act.rand
        nume_profi = separa_nume(r.profesor)
        o = Ora(
            id_profesor=profesori[nume_profi[0][0]].id_profesor if nume_profi else None,
            id_materie=materii[slugify(r.materie)[:180]].id_materie,
            id_sala=sali[r.sala.nume].id_sala if r.sala else None,
            id_grupa=ids[act.proprietar],
            id_perioada=p.id_perioada,
            tip_ora_materie=r.tip,
            ora_inceput=r.inceput,
            ora_sfarsit=r.sfarsit,
            zi_saptamana=r.zi,
            frecventa=r.frecventa,
            saptamani=r.saptamani,
            semigrupa=r.semigrupa,
            sectiune=r.sectiune,
            sursa_pagina=f"{sursa}:L{act.linii[0]}"[:60],
        )
        db.add(o)
        ore.append((o, act.legaturi))
        if len(nume_profi) > 1:
            coprofi.append((o, nume_profi[1:]))
    db.flush()
    db.add_all(
        OraProfesor(id_ora=o.id_ora, id_profesor=profesori[nume].id_profesor, saptamani=sapt)
        for o, lista in coprofi
        for nume, sapt in lista
        if profesori[nume].id_profesor != o.id_profesor
    )
    legaturi = [
        OraGrupa(id_ora=o.id_ora, id_grupa=ids[c]) for o, chei in ore for c in chei
    ]
    db.add_all(legaturi)
    db.flush()

    sterse_noduri = curata_noduri(db, an, set(ids.values()))

    acum = datetime.now().replace(microsecond=0)
    s = db.scalar(
        select(SursaOrar).where(
            SursaOrar.an_univ == an, SursaOrar.semestru == semestru, SursaOrar.fel == fel
        )
    )
    if s is None:
        s = SursaOrar(an_univ=an, semestru=semestru, fel=fel)
        db.add(s)
    s.url = f"{nume_fisier[:180]} · sha256:{amprenta[:16]}"
    s.actualizat = s.verificat_la = s.ingestat_la = acum
    db.flush()

    return RezultatImport(
        id_perioada=p.id_perioada,
        ore_sterse=sterse,
        ore_inserate=len(ore),
        legaturi=len(legaturi),
        noduri_create=create,
        noduri_sterse=sterse_noduri,
        profesori_noi=prof_noi,
        sali_noi=sali_noi,
        materii_noi=materii_noi,
    )


def numar_ore(db: Session, id_perioada: int) -> int:
    return db.scalar(select(func.count()).select_from(Ora).where(Ora.id_perioada == id_perioada)) or 0
