"""Planul unei perioade (CERINTA_PLAN) desfăcut în activități (ACTIVITATE).

O linie din plan e o componentă a unei discipline la o formațiune: „curs POO la seria 14”
(nivel formatiune) sau „laborator POO la fiecare grupă a seriei 14” (nivel grupa). Desfacerea e
idempotentă: activitățile existente ale liniei se actualizează pe loc (cheia: grupa și
semigrupa), deci plasările din variante rămân; cele care nu mai corespund se șterg. Activitățile
fără linie (preluate din orar) nu sunt atinse."""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db.models import (
    Activitate, ActivitateGrupa, ActivitateProfesor, CerintaCoprofesor, CerintaGrupa, CerintaPlan, CerintaProfesor, Disponibilitate, GenPlasare, Grupa, Perioada, Profesor,
)
from ..domain.sali import categorie_pentru_tip
from .date import Ierarhie
from .instanta import NR_ORE, NR_ZILE, ZILE
from .repartizare import Candidat, DeRepartizat, repartizeaza


def nume_tip(tip: str) -> str:
    """Tipul din plan → tipul activității, ca în orarul importat."""
    return {"laborator": "Lab"}.get(tip, tip)


def sufix_semigrupa(g: Grupa) -> str:
    """„Grupa 141 Gr_1” → „Gr_1” (convenția importului)."""
    return g.nume.split()[-1][:8]


def grupe_sub(ier: Ierarhie, nod: int) -> list[int]:
    """Grupele de sub un nod (sau nodul însuși, dacă e grupă), în ordinea numelor."""
    g = ier.noduri.get(nod)
    if g is None:
        return []
    if g.tip == "grupa":
        return [nod]
    rez: list[int] = []
    for c in ier.copii.get(nod, []):
        if ier.noduri[c].tip in ("specializare", "serie", "grupa"):
            rez += grupe_sub(ier, c)
    return sorted(set(rez), key=lambda i: ier.noduri[i].nume)


def tinte_linie(ier: Ierarhie, c: CerintaPlan) -> list[tuple[int, str | None]]:
    """Formațiunile pe care se desface o linie: (id_grupa, semigrupa)."""
    g = ier.noduri.get(c.id_formatiune)
    if g is None:
        return []
    if g.tip == "semigrupa" and g.parinte in ier.noduri:
        return [(g.parinte, sufix_semigrupa(g))]  # convenția importului: grupa + semigrupa
    if c.nivel == "formatiune" or g.tip in ("optional", "semigrupa"):
        return [(g.id_grupa, None)]
    grupe = grupe_sub(ier, g.id_grupa) or [g.id_grupa]
    if c.nivel == "grupa":
        return [(x, None) for x in grupe]
    rez: list[tuple[int, str | None]] = []
    for x in grupe:
        sg = sorted(
            (ier.noduri[s] for s in ier.copii.get(x, []) if ier.noduri[s].tip == "semigrupa"), key=lambda s: s.nume
        )
        rez += [(x, sufix_semigrupa(s)) for s in sg] or [(x, None)]
    return rez


@dataclass
class RezumatExpandare:
    create: int = 0
    actualizate: int = 0
    sterse: int = 0
    fara_profesor: int = 0
    avertismente: list[str] = field(default_factory=list)

    def ca_dict(self) -> dict:
        return {
            "create": self.create, "actualizate": self.actualizate, "sterse": self.sterse,
            "fara_profesor": self.fara_profesor, "avertismente": self.avertismente,
        }


def expandeaza(db: Session, id_perioada: int) -> RezumatExpandare:
    p = db.get(Perioada, id_perioada)
    if p is None:
        raise ValueError("perioada nu există")
    ier = Ierarhie.a_anului(db, p.an_univ)
    linii = list(db.scalars(select(CerintaPlan).where(CerintaPlan.id_perioada == id_perioada).order_by(CerintaPlan.id)))
    echipe: dict[int, set[int]] = {}
    for cp in db.scalars(select(CerintaProfesor).where(CerintaProfesor.id_cerinta.in_([c.id for c in linii] or [-1]))):
        echipe.setdefault(cp.id_cerinta, set()).add(cp.id_profesor)
    coprofi: dict[int, list[tuple[int, str | None]]] = {}
    for cc in db.scalars(select(CerintaCoprofesor).where(CerintaCoprofesor.id_cerinta.in_([c.id for c in linii] or [-1]))):
        coprofi.setdefault(cc.id_cerinta, []).append((cc.id_profesor, cc.saptamani))
    existente: dict[tuple[int, int, str | None], Activitate] = {}
    for a in db.scalars(
        select(Activitate).where(Activitate.id_perioada == id_perioada, Activitate.id_cerinta.isnot(None))
    ):
        existente[(a.id_cerinta, a.id_grupa, a.semigrupa)] = a

    # formațiunile care mai participă: ale liniei; la un pachet fără ele, cele din alte perioade
    legate_linie: dict[int, set[int]] = {}
    for cg in db.scalars(select(CerintaGrupa).where(CerintaGrupa.id_cerinta.in_([c.id for c in linii] or [-1]))):
        if cg.id_grupa in ier.noduri:
            legate_linie.setdefault(cg.id_cerinta, set()).add(cg.id_grupa)
    pachete = {
        c.id_formatiune for c in linii if c.id_formatiune in ier.noduri and ier.noduri[c.id_formatiune].tip == "optional"
    }
    tinte_pachet: dict[int, set[int]] = {}
    if pachete:
        for g, t in db.execute(
            select(Activitate.id_grupa, ActivitateGrupa.id_grupa)
            .join(ActivitateGrupa, ActivitateGrupa.id_activitate == Activitate.id_activitate)
            .where(Activitate.id_grupa.in_(pachete))
        ):
            tinte_pachet.setdefault(g, set()).add(t)

    rez = RezumatExpandare()
    pastrate: set[int] = set()
    dorite: list[tuple[Activitate, set[int]]] = []
    #: activitățile liniilor cu titular → ceilalți profesori (linia e sursa lor)
    dorite_profi: list[tuple[Activitate, CerintaPlan]] = []
    for c in linii:
        tinte = tinte_linie(ier, c)
        if not tinte:
            rez.avertismente.append(f"linia {c.id}: formațiunea nu există în anul {p.an_univ}")
            continue
        echipa = echipe.get(c.id, set())
        for id_grupa, sg in tinte:
            a = existente.get((c.id, id_grupa, sg))
            if a is None:
                a = Activitate(id_perioada=id_perioada, id_cerinta=c.id, id_grupa=id_grupa, semigrupa=sg)
                db.add(a)
                rez.create += 1
            else:
                rez.actualizate += 1
            # legăturile au sens doar când activitatea e chiar a formațiunii liniei
            legate = legate_linie.get(c.id, set()) if id_grupa == c.id_formatiune and sg is None else set()
            if ier.noduri[id_grupa].tip == "optional" and not legate:
                legate = tinte_pachet.get(id_grupa, set())
                if not legate:
                    rez.avertismente.append(
                        f"{ier.noduri[id_grupa].nume}: pachetul nu are formațiuni țintă; adaugă-le la „participă și”"
                    )
            dorite.append((a, legate - {id_grupa}))
            a.id_materie = c.id_materie
            a.tip = nume_tip(c.tip)
            a.durata = c.durata
            a.tipar = c.tipar
            a.saptamani = c.saptamani
            a.categorie_sala = c.categorie_sala or categorie_pentru_tip(c.tip)
            a.id_sala_fixa = c.id_sala_fixa
            if c.id_profesor is not None:
                a.id_profesor = c.id_profesor
                dorite_profi.append((a, c))
            elif not a.profesor_fixat and a.id_profesor is not None and a.id_profesor not in echipa:
                a.id_profesor = None  # a ieșit din echipă: se repartizează din nou
            if a.id_profesor is None:
                rez.fara_profesor += 1
    db.flush()
    actuale: dict[int, set[int]] = {}
    ids = [a.id_activitate for a, _ in dorite]
    for ag in db.scalars(select(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_(ids or [-1]))):
        actuale.setdefault(ag.id_activitate, set()).add(ag.id_grupa)
    for a, legate in dorite:
        pastrate.add(a.id_activitate)
        if actuale.get(a.id_activitate, set()) != legate:
            db.execute(delete(ActivitateGrupa).where(ActivitateGrupa.id_activitate == a.id_activitate))
            db.add_all(ActivitateGrupa(id_activitate=a.id_activitate, id_grupa=t) for t in sorted(legate))
    actuali: dict[int, set[tuple[int, str | None]]] = {}
    ids = [a.id_activitate for a, _ in dorite_profi]
    for ap in db.scalars(select(ActivitateProfesor).where(ActivitateProfesor.id_activitate.in_(ids or [-1]))):
        actuali.setdefault(ap.id_activitate, set()).add((ap.id_profesor, ap.saptamani))
    for a, c in dorite_profi:
        vrem = {(pid, sapt) for pid, sapt in coprofi.get(c.id, []) if pid != a.id_profesor}
        if actuali.get(a.id_activitate, set()) != vrem:
            db.execute(delete(ActivitateProfesor).where(ActivitateProfesor.id_activitate == a.id_activitate))
            db.add_all(
                ActivitateProfesor(id_activitate=a.id_activitate, id_profesor=pid, saptamani=sapt) for pid, sapt in sorted(vrem, key=str)
            )
    rez.avertismente = sorted(set(rez.avertismente))

    de_sters = [a.id_activitate for a in existente.values() if a.id_activitate not in pastrate]
    if de_sters:
        sterge_activitati(db, de_sters)
        rez.sterse = len(de_sters)
    db.flush()
    return rez


def sterge_activitati(db: Session, ids: list[int]) -> None:
    """Și plasările lor din variante (SQLite din teste nu aplică ON DELETE CASCADE)."""
    db.execute(delete(GenPlasare).where(GenPlasare.id_activitate.in_(ids)))
    db.execute(delete(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_(ids)))
    db.execute(delete(ActivitateProfesor).where(ActivitateProfesor.id_activitate.in_(ids)))
    db.execute(delete(Activitate).where(Activitate.id_activitate.in_(ids)).execution_options(synchronize_session="fetch"))


# ---------------------------------------------------------------- repartizarea profesorilor


def ore_saptamanale(a: Activitate) -> float:
    return a.durata / 2 if a.tipar == "bisaptamanal" else float(a.durata)


def capacitati(db: Session, id_perioada: int, profesori: set[int]) -> dict[int, int]:
    """Orele disponibile pe săptămână: grila generatorului minus orele marcate indisponibile."""
    indisp = dict(
        db.execute(
            select(Disponibilitate.id_profesor, func.count())
            .where(
                Disponibilitate.id_perioada == id_perioada,
                Disponibilitate.stare == "indisponibil",
                Disponibilitate.zi.in_(ZILE),
                Disponibilitate.id_profesor.in_(profesori or {-1}),
            )
            .group_by(Disponibilitate.id_profesor)
        ).all()
    )
    return {p: NR_ZILE * NR_ORE - indisp.get(p, 0) for p in profesori}


def repartizeaza_perioada(db: Session, id_perioada: int, doar_goale: bool = True) -> dict:
    """Alege profesorii activităților din linii cu echipă. `doar_goale`: doar cele fără profesor
    (altfel le reface pe toate, mai puțin cele fixate de mână)."""
    linii = {
        c.id: c for c in db.scalars(select(CerintaPlan).where(CerintaPlan.id_perioada == id_perioada))
    }
    echipe: dict[int, list[Candidat]] = {}
    for cp in db.scalars(select(CerintaProfesor).where(CerintaProfesor.id_cerinta.in_(list(linii) or [-1]))):
        echipe.setdefault(cp.id_cerinta, []).append(Candidat(cp.id_profesor, cp.max_ore))
    acts = list(db.scalars(select(Activitate).where(Activitate.id_perioada == id_perioada)))

    def de_repartizat(a: Activitate) -> bool:
        c = linii.get(a.id_cerinta) if a.id_cerinta else None
        if c is None or c.id_profesor is not None or a.profesor_fixat or c.id not in echipe:
            return False
        return a.id_profesor is None or not doar_goale

    mobile = [a for a in acts if de_repartizat(a)]
    ids_mobile = {a.id_activitate for a in mobile}
    fixa: dict[int, float] = {}
    deja: dict[tuple[int | None, int], set[int]] = {}
    for a in acts:
        if a.id_activitate in ids_mobile or a.id_profesor is None:
            continue
        fixa[a.id_profesor] = fixa.get(a.id_profesor, 0) + ore_saptamanale(a)
        deja.setdefault((a.id_materie, a.id_grupa), set()).add(a.id_profesor)
    # ceilalți profesori ai activităților („A / B”) au și ei orele încărcate
    ore_act = {a.id_activitate: ore_saptamanale(a) for a in acts}
    for ap in db.scalars(select(ActivitateProfesor).where(ActivitateProfesor.id_activitate.in_(list(ore_act) or [-1]))):
        if ap.id_activitate not in ids_mobile:
            fixa[ap.id_profesor] = fixa.get(ap.id_profesor, 0) + ore_act[ap.id_activitate]
    toti = set(fixa) | {c.id for e in echipe.values() for c in e}
    rez = repartizeaza(
        [DeRepartizat(a.id_activitate, a.id_cerinta, ore_saptamanale(a), a.id_grupa, a.id_materie) for a in mobile],
        echipe,
        fixa,
        capacitati(db, id_perioada, toti),
        deja,
    )
    schimbate = 0
    for a in mobile:
        nou = rez.alocari.get(a.id_activitate)
        if nou != a.id_profesor:
            a.id_profesor = nou
            schimbate += 1
    db.flush()
    cap = capacitati(db, id_perioada, set(rez.incarcare))
    nume = {p.id_profesor: p.nume for p in db.scalars(select(Profesor).where(Profesor.id_profesor.in_(toti or {-1})))}
    neatribuite = []
    for a in mobile:
        if a.id_activitate in rez.neatribuite:
            g = db.get(Grupa, a.id_grupa)
            neatribuite.append(f"{g.nume if g else '?'}{' ' + a.semigrupa if a.semigrupa else ''} · {a.tip}")
    return {
        "repartizate": len(rez.alocari),
        "schimbate": schimbate,
        "neatribuite": neatribuite,
        "incarcare": sorted(
            (
                {"id": p, "nume": nume.get(p, "?"), "ore": o, "disponibile": cap.get(p, 0)}
                for p, o in rez.incarcare.items()
                if o > 0 or p in toti
            ),
            key=lambda x: (-x["ore"], x["nume"]),
        ),
        "supraincarcati": [nume.get(p, "?") for p in rez.supraincarcati],
    }
