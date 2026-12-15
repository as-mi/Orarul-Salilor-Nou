"""Legătura generatorului cu baza de date: instanța din cerințe, preluarea cerințelor din orarul
publicat, variantele (citire / scriere) și publicarea unei variante în orarul public."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.models import (
    Activitate, ActivitateGrupa, ActivitateProfesor, Disponibilitate, GenPlasare, GenVarianta, Grupa, Materie, Ora, OraGrupa,
    OraProfesor, PachetConfig, Perioada, Profesor, Sala,
)
from ..domain.coprofesori import masti_echipa
from ..domain.sali import categorie_implicita, categorie_pentru_tip
from ..domain.saptamani import parse_interval_saptamani
from .instanta import (
    NR_ZILE, TOATE_SAPTAMANILE, ZILE, Act, Atom, Config, Instanta, Pachet, Plasare, Prof, SalaG, e_curs,
)
from .verificare import Evaluare, evalueaza


def categorie_sala(s: Sala) -> str:
    return s.categorie or categorie_implicita(s.nume, s.tip)


def eticheta_grupa(g: Grupa, semigrupa: str | None = None) -> str:
    return g.nume + (f" {semigrupa.replace('_', ' ')}" if semigrupa and semigrupa not in g.nume else "")


@dataclass
class Ierarhie:
    noduri: dict[int, Grupa]
    copii: dict[int, list[int]]

    @classmethod
    def a_anului(cls, db: Session, an: str) -> Ierarhie:
        noduri = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an))}
        copii: dict[int, list[int]] = {}
        for g in noduri.values():
            if g.parinte in noduri:
                copii.setdefault(g.parinte, []).append(g.id_grupa)
        return cls(noduri, copii)

    def frunze(self, nod: int) -> set[int]:
        """Atomii de sub un nod: frunzele care nu sunt pachete."""
        g = self.noduri.get(nod)
        if g is None or g.tip == "optional":
            return set()
        fii = [c for c in self.copii.get(nod, []) if self.noduri[c].tip != "optional"]
        if not fii:
            return {nod}
        rez: set[int] = set()
        for c in fii:
            rez |= self.frunze(c)
        return rez

    def semigrupa(self, nod: int, nume: str) -> int | None:
        for c in self.copii.get(nod, []):
            if self.noduri[c].tip == "semigrupa" and self.noduri[c].nume.endswith(nume):
                return c
        return None


def incarca_instanta(db: Session, id_perioada: int, config: Config | None = None) -> Instanta:
    p = db.get(Perioada, id_perioada)
    if p is None:
        raise ValueError("perioada nu există")
    ier = Ierarhie.a_anului(db, p.an_univ)
    acts_db = list(db.scalars(select(Activitate).where(Activitate.id_perioada == id_perioada)))
    legaturi: dict[int, list[int]] = {}
    for ag in db.scalars(
        select(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_([a.id_activitate for a in acts_db] or [-1]))
    ):
        legaturi.setdefault(ag.id_activitate, []).append(ag.id_grupa)
    coprofi = coprofesori_activitati(db, [a.id_activitate for a in acts_db])
    materii = {m.id_materie: m for m in db.scalars(select(Materie))}
    sali_db = {s.id_sala: s for s in db.scalars(select(Sala))}

    # pachetele și țintele lor (frunzele formațiunilor legate de activitățile pachetului)
    tinte_pachet: dict[int, set[int]] = {}
    for a in acts_db:
        g = ier.noduri.get(a.id_grupa)
        if g is not None and g.tip == "optional":
            t = tinte_pachet.setdefault(g.id_grupa, set())
            for nod in legaturi.get(a.id_activitate, []):
                t |= ier.frunze(nod)
    alegeri = {c.id_grupa: c.alegeri for c in db.scalars(select(PachetConfig))}
    pachete = {
        pid: Pachet(pid, ier.noduri[pid].nume, frozenset(t), alegeri.get(pid, 1)) for pid, t in tinte_pachet.items()
    }

    atomi_folositi: set[int] = set().union(*tinte_pachet.values()) if tinte_pachet else set()
    acts: dict[int, Act] = {}
    for a in acts_db:
        g = ier.noduri.get(a.id_grupa)
        if g is None:
            continue
        if g.tip == "optional":
            atomi: set[int] = set()
            pachet = g.id_grupa
        else:
            pachet = None
            sursa = a.id_grupa
            if a.semigrupa and g.tip == "grupa":
                sursa = ier.semigrupa(g.id_grupa, a.semigrupa) or sursa
            atomi = set(ier.frunze(sursa))
            for nod in legaturi.get(a.id_activitate, []):
                atomi |= ier.frunze(nod)
        atomi_folositi |= atomi
        masca = parse_interval_saptamani(a.saptamani) or set(TOATE_SAPTAMANILE)
        masca &= TOATE_SAPTAMANILE
        studenti = a.nr_studenti
        if studenti is None and atomi and all(ier.noduri[x].nr_studenti for x in atomi):
            studenti = sum(ier.noduri[x].nr_studenti or 0 for x in atomi)
        m = materii.get(a.id_materie) if a.id_materie else None
        masca = frozenset(masca or TOATE_SAPTAMANILE)
        acts[a.id_activitate] = Act(
            id=a.id_activitate,
            materie=m.nume if m else "?",
            tip=a.tip or "",
            durata=a.durata,
            bisapt=a.tipar == "bisaptamanal",
            masca=masca,
            atomi=frozenset(atomi),
            pachet=pachet,
            curs=e_curs(a.tip),
            profesor=a.id_profesor,
            categorie=a.categorie_sala or categorie_pentru_tip(a.tip),
            sala_fixa=a.id_sala_fixa,
            studenti=studenti,
            eticheta=eticheta_grupa(g, a.semigrupa),
            id_materie=a.id_materie,
            echipa=masti_echipa(masca, a.id_profesor, coprofi.get(a.id_activitate, [])),
        )

    atomi_inst = {
        x: Atom(x, ier.noduri[x].nume, ier.noduri[x].nr_studenti) for x in sorted(atomi_folositi) if x in ier.noduri
    }

    fixe = {a.id_sala_fixa for a in acts_db if a.id_sala_fixa}
    sali = {
        s.id_sala: SalaG(s.id_sala, s.nume, categorie_sala(s), s.nr_locuri, s.corp)
        for s in sali_db.values()
        if s.id_sala in fixe or (s.tip == "fizica" and not s.blocata)
    }

    ids_prof = {a.id_profesor for a in acts_db if a.id_profesor} | {
        p for lista in coprofi.values() for p, _s in lista
    }
    disp: dict[int, dict[str, set]] = {}
    for d in db.scalars(
        select(Disponibilitate).where(Disponibilitate.id_perioada == id_perioada, Disponibilitate.id_profesor.in_(ids_prof or {-1}))
    ):
        if d.zi in ZILE:
            disp.setdefault(d.id_profesor, {"indisponibil": set(), "preferat": set()})[d.stare].add((ZILE.index(d.zi), d.ora))
    profesori = {
        pr.id_profesor: Prof(
            pr.id_profesor,
            pr.nume,
            pr.fel == "asociat",
            frozenset(disp.get(pr.id_profesor, {}).get("indisponibil", ())),
            frozenset(disp.get(pr.id_profesor, {}).get("preferat", ())),
        )
        for pr in db.scalars(select(Profesor).where(Profesor.id_profesor.in_(ids_prof or {-1})))
    }
    return Instanta(acts, sali, atomi_inst, profesori, pachete, config or Config())


def coprofesori_activitati(db: Session, ids: list[int]) -> dict[int, list[tuple[int, str | None]]]:
    rez: dict[int, list[tuple[int, str | None]]] = {}
    for x in db.scalars(
        select(ActivitateProfesor)
        .where(ActivitateProfesor.id_activitate.in_(ids or [-1]))
        .order_by(ActivitateProfesor.id_activitate, ActivitateProfesor.saptamani, ActivitateProfesor.id_profesor)
    ):
        rez.setdefault(x.id_activitate, []).append((x.id_profesor, x.saptamani))
    return rez


def coprofesori_ore(db: Session, ids: list[int]) -> dict[int, list[tuple[int, str | None]]]:
    rez: dict[int, list[tuple[int, str | None]]] = {}
    for x in db.scalars(
        select(OraProfesor).where(OraProfesor.id_ora.in_(ids or [-1])).order_by(OraProfesor.id_ora, OraProfesor.saptamani, OraProfesor.id_profesor)
    ):
        rez.setdefault(x.id_ora, []).append((x.id_profesor, x.saptamani))
    return rez


# ---------------------------------------------------------------- cerințe din orarul publicat


def _durata(o: Ora) -> int:
    minute = (o.ora_sfarsit.hour * 60 + o.ora_sfarsit.minute) - (o.ora_inceput.hour * 60 + o.ora_inceput.minute)
    return max(1, min(6, math.ceil(minute / 60 - 0.2)))


def preia_din_orar(db: Session, id_perioada: int) -> dict:
    """Înlocuiește cerințele perioadei preluate din orar cu activitățile din orarul publicat și
    creează varianta „Orarul actual”, ca reper pentru cost. Șterge variantele vechi ale perioadei.
    Activitățile desfăcute din plan (ID_CERINTA) rămân."""
    db.execute(delete(GenVarianta).where(GenVarianta.id_perioada == id_perioada).execution_options(synchronize_session="fetch"))
    db.execute(
        delete(Activitate)
        .where(Activitate.id_perioada == id_perioada, Activitate.id_cerinta.is_(None))
        .execution_options(synchronize_session="fetch")
    )
    db.execute(
        delete(ActivitateGrupa)
        .where(ActivitateGrupa.id_activitate.not_in(select(Activitate.id_activitate)))
        .execution_options(synchronize_session="fetch")
    )
    sali = {s.id_sala: s for s in db.scalars(select(Sala))}
    ore = list(db.scalars(select(Ora).where(Ora.id_perioada == id_perioada).order_by(Ora.id_ora)))
    legaturi: dict[int, list[int]] = {}
    for og in db.scalars(select(OraGrupa).where(OraGrupa.id_ora.in_([o.id_ora for o in ore] or [-1]))):
        legaturi.setdefault(og.id_ora, []).append(og.id_grupa)
    coprofi = coprofesori_ore(db, [o.id_ora for o in ore])

    perechi: list[tuple[Activitate, Ora]] = []
    for o in ore:
        s = sali.get(o.id_sala) if o.id_sala else None
        cat = categorie_sala(s) if s else categorie_pentru_tip(o.tip_ora_materie)
        a = Activitate(
            id_perioada=id_perioada,
            id_materie=o.id_materie,
            tip=o.tip_ora_materie,
            durata=_durata(o),
            tipar="bisaptamanal" if o.frecventa else "saptamanal",
            saptamani=o.saptamani,
            id_grupa=o.id_grupa,
            semigrupa=o.semigrupa,
            id_profesor=o.id_profesor,
            categorie_sala=cat,
            # sălile externe, online și laboratoarele specializate rămân fixe
            id_sala_fixa=o.id_sala if s is not None and cat in ("extern", "laborator_specializat") else None,
            id_ora_sursa=o.id_ora,
        )
        db.add(a)
        perechi.append((a, o))
    db.flush()
    db.add_all(
        ActivitateGrupa(id_activitate=a.id_activitate, id_grupa=g)
        for a, o in perechi
        for g in sorted(set(legaturi.get(o.id_ora, [])))
    )
    db.add_all(
        ActivitateProfesor(id_activitate=a.id_activitate, id_profesor=pid, saptamani=sapt)
        for a, o in perechi
        for pid, sapt in coprofi.get(o.id_ora, [])
        if pid != a.id_profesor
    )
    db.flush()

    plasari: dict[int, Plasare] = {}
    for a, o in perechi:
        if o.zi_saptamana in ZILE:
            plasari[a.id_activitate] = Plasare(
                ZILE.index(o.zi_saptamana), o.ora_inceput.hour, o.frecventa, o.id_sala
            )
    inst = incarca_instanta(db, id_perioada)
    ev = evalueaza(inst, plasari)
    v = salveaza_varianta(db, id_perioada, "Orarul actual", "orar_actual", plasari, ev)
    return {"activitati": len(perechi), "id_varianta": v.id, "cost": ev.cost, "incalcari": len(ev.incalcari)}


# ---------------------------------------------------------------- variante


@dataclass
class Blocare:
    timp: bool
    sala: bool


def citeste_varianta(db: Session, id_varianta: int) -> tuple[dict[int, Plasare], dict[int, Blocare]]:
    plasari: dict[int, Plasare] = {}
    blocari: dict[int, Blocare] = {}
    for p in db.scalars(select(GenPlasare).where(GenPlasare.id_varianta == id_varianta)):
        if p.zi not in ZILE:
            continue
        plasari[p.id_activitate] = Plasare(ZILE.index(p.zi), p.ora, p.paritate, p.id_sala)
        if p.blocat_timp or p.blocat_sala:
            blocari[p.id_activitate] = Blocare(p.blocat_timp, p.blocat_sala)
    return plasari, blocari


def raport_json(ev: Evaluare, extra: dict | None = None) -> str:
    return json.dumps({**ev.ca_dict(), **(extra or {})}, ensure_ascii=False)


def salveaza_varianta(
    db: Session,
    id_perioada: int,
    nume: str,
    sursa: str,
    plasari: dict[int, Plasare],
    ev: Evaluare,
    blocari: dict[int, Blocare] | None = None,
    extra: dict | None = None,
) -> GenVarianta:
    v = GenVarianta(
        id_perioada=id_perioada,
        nume=nume[:120],
        sursa=sursa,
        creata_la=datetime.now().replace(microsecond=0),
        cost=ev.cost,
        raport=raport_json(ev, extra),
    )
    db.add(v)
    db.flush()
    blocari = blocari or {}
    db.add_all(
        GenPlasare(
            id_varianta=v.id,
            id_activitate=aid,
            zi=ZILE[p.zi],
            ora=p.ora,
            paritate=p.paritate,
            id_sala=p.sala,
            blocat_timp=bool(blocari.get(aid) and blocari[aid].timp),
            blocat_sala=bool(blocari.get(aid) and blocari[aid].sala),
        )
        for aid, p in plasari.items()
        if 0 <= p.zi < NR_ZILE
    )
    db.flush()
    return v


def publica(db: Session, v: GenVarianta) -> dict:
    """Înlocuiește orarul public al perioadei cu varianta; refuză o variantă cu încălcări."""
    inst = incarca_instanta(db, v.id_perioada)
    plasari, _ = citeste_varianta(db, v.id)
    ev = evalueaza(inst, plasari)
    if not ev.valida:
        raise ValueError(f"varianta are {len(ev.incalcari)} încălcări ale constrângerilor obligatorii")
    acts = {a.id_activitate: a for a in db.scalars(select(Activitate).where(Activitate.id_perioada == v.id_perioada))}
    legaturi: dict[int, list[int]] = {}
    for ag in db.scalars(select(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_(list(acts) or [-1]))):
        legaturi.setdefault(ag.id_activitate, []).append(ag.id_grupa)
    coprofi = coprofesori_activitati(db, list(acts))

    sterse = db.execute(
        delete(Ora).where(Ora.id_perioada == v.id_perioada).execution_options(synchronize_session="fetch")
    ).rowcount or 0
    db.execute(
        delete(OraGrupa).where(OraGrupa.id_ora.not_in(select(Ora.id_ora))).execution_options(synchronize_session="fetch")
    )
    db.execute(
        delete(OraProfesor).where(OraProfesor.id_ora.not_in(select(Ora.id_ora))).execution_options(synchronize_session="fetch")
    )
    noi: list[tuple[Activitate, Ora]] = []
    for aid, p in plasari.items():
        a = acts.get(aid)
        if a is None:
            continue
        o = Ora(
            id_profesor=a.id_profesor,
            id_materie=a.id_materie,
            id_sala=p.sala if p.sala is not None else a.id_sala_fixa,
            id_grupa=a.id_grupa,
            id_perioada=v.id_perioada,
            tip_ora_materie=a.tip,
            ora_inceput=time(p.ora, 0),
            ora_sfarsit=time(p.ora + a.durata, 0) if p.ora + a.durata < 24 else time(23, 59),
            zi_saptamana=ZILE[p.zi],
            frecventa=p.paritate if a.tipar == "bisaptamanal" else None,
            saptamani=a.saptamani,
            semigrupa=a.semigrupa,
            sursa_pagina=f"generator:V{v.id}"[:60],
        )
        db.add(o)
        noi.append((a, o))
    db.flush()
    for a, o in noi:
        a.id_ora_sursa = o.id_ora
        db.add_all(OraGrupa(id_ora=o.id_ora, id_grupa=g) for g in sorted(set(legaturi.get(a.id_activitate, []))))
        db.add_all(
            OraProfesor(id_ora=o.id_ora, id_profesor=pid, saptamani=sapt)
            for pid, sapt in coprofi.get(a.id_activitate, [])
            if pid != a.id_profesor
        )
    v.publicata_la = datetime.now().replace(microsecond=0)
    db.flush()
    return {"ore_sterse": sterse, "ore_inserate": len(noi)}


def vecinatate(db: Session, inst: Instanta, baza: dict[int, Plasare], spec: dict | None) -> set[int] | None:
    """Activitățile care se pot mișca la re-optimizare. `spec`: {"fel": "tot" | "grupa" | "profesor"
    | "zi" | "activitati", "id": ..., "ids": [...]}; None / "tot" = toate."""
    if not spec or spec.get("fel") in (None, "tot"):
        return None
    fel = spec["fel"]
    if fel == "activitati":
        return {int(i) for i in spec.get("ids") or [] if int(i) in inst.acts}
    if fel == "profesor":
        return {a.id for a in inst.acts.values() if int(spec["id"]) in a.ids_profi}
    if fel == "zi":
        d = int(spec["id"])
        return {a for a, p in baza.items() if p.zi == d and a in inst.acts}
    if fel == "grupa":
        g = db.get(Grupa, int(spec["id"]))
        if g is None:
            return set()
        if g.tip == "optional":
            return {a.id for a in inst.acts.values() if a.pachet == g.id_grupa}
        atomi = Ierarhie.a_anului(db, g.an_universitar).frunze(g.id_grupa)
        return {a.id for a in inst.acts.values() if inst.atomi_ocupati(a) & atomi}
    raise ValueError(f"vecinătate necunoscută: {fel}")
