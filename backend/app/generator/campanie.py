"""O campanie nouă (perioadă de generat), cu refolosire modulară dintr-o campanie trecută.

Părțile se aleg independent (oricare, toate sau niciuna):
- `structura`: arborele de formațiuni al anului sursă, copiat în anul nou (îmbinat după slug);
  în același an universitar formațiunile sunt deja comune;
- `cerinte`: planul (liniile cu echipele lor), formațiunile potrivite după slug. Dacă sursa nu
  are plan, ci doar orarul publicat (sau cerințele preluate din el), planul se deduce: activitățile
  aceleiași discipline, de același tip, pe toate grupele unei serii devin o linie pe serie, cu
  echipa formată din profesorii care le-au ținut;
- `disponibilitate`: orele marcate de profesori, ca punct de plecare;
- `setari`: configurația ultimei rulări terminate, ca valori implicite la rulări.

Sălile, profesorii și disciplinele sunt globale: se refolosesc oricum."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import (
    Activitate, ActivitateGrupa, CerintaCoprofesor, CerintaGrupa, CerintaPlan, CerintaProfesor, Disponibilitate, DisponibilitateStare,
    GenRulare, Grupa,
    Ora, OraGrupa, PachetConfig, Perioada, Sala, Setare,
)
from ..domain.an_universitar import valideaza_an
from ..domain.sali import categorie_pentru_tip
from .date import Ierarhie, _durata, categorie_sala, coprofesori_activitati, coprofesori_ore
from .disponibilitate_csv import marcheaza
from .plan import expandeaza, grupe_sub, sufix_semigrupa

PARTI = ("structura", "cerinte", "disponibilitate", "setari")


def cheie_setari(id_perioada: int) -> str:
    return f"generator.config.{id_perioada}"


def tip_plan(tip: str | None) -> str:
    t = (tip or "").lower()
    if "curs" in t:
        return "curs"
    if "lab" in t:
        return "laborator"
    if "proi" in t:
        return "proiect"
    return "seminar"


@dataclass
class Raport:
    id_perioada: int = 0
    creata: bool = True
    structura: dict = field(default_factory=dict)
    cerinte: dict = field(default_factory=dict)
    disponibilitate: dict = field(default_factory=dict)
    setari: dict = field(default_factory=dict)
    avertismente: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- structura


def copiaza_structura(db: Session, an_sursa: str, an: str) -> tuple[dict[int, int], dict]:
    """Copiază arborele anului sursă în anul nou; nodurile cu același slug se refolosesc.
    Întoarce corespondența id_sursă → id_nou."""
    sursa = Ierarhie.a_anului(db, an_sursa)
    dupa_slug = {g.slug: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an))}
    harta: dict[int, int] = {}
    create = refolosite = 0

    def copiaza(i: int) -> int:
        nonlocal create, refolosite
        if i in harta:
            return harta[i]
        g = sursa.noduri[i]
        parinte = copiaza(g.parinte) if g.parinte in sursa.noduri else None
        nou = dupa_slug.get(g.slug)
        if nou is None:
            nou = Grupa(
                parinte=parinte, nume=g.nume, an_universitar=an, tip=g.tip, slug=g.slug,
                specializare=g.specializare, an_studiu=g.an_studiu, nr_studenti=g.nr_studenti,
            )
            db.add(nou)
            db.flush()
            dupa_slug[g.slug] = nou
            create += 1
        else:
            refolosite += 1
        harta[i] = nou.id_grupa
        return nou.id_grupa

    for i in sorted(sursa.noduri):
        copiaza(i)
    pachete = 0
    for c in db.scalars(select(PachetConfig).where(PachetConfig.id_grupa.in_(list(harta) or [-1]))):
        if db.get(PachetConfig, harta[c.id_grupa]) is None:
            db.add(PachetConfig(id_grupa=harta[c.id_grupa], alegeri=c.alegeri))
            pachete += 1
    db.flush()
    return harta, {"create": create, "refolosite": refolosite, "pachete": pachete}


def harta_dupa_slug(db: Session, an_sursa: str, an: str) -> dict[int, int]:
    if an_sursa == an:
        return {g.id_grupa: g.id_grupa for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an))}
    noi = {g.slug: g.id_grupa for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an))}
    return {
        g.id_grupa: noi[g.slug] for g in db.scalars(select(Grupa).where(Grupa.an_universitar == an_sursa)) if g.slug in noi
    }


# ---------------------------------------------------------------- planul


@dataclass(frozen=True)
class Element:
    """O activitate a sursei, din ACTIVITATE sau din ORA."""

    materie: int | None
    tip: str | None
    durata: int
    tipar: str
    saptamani: str | None
    categorie: str | None
    sala_fixa: int | None
    grupa: int
    semigrupa: str | None
    profesor: int | None
    #: Formațiunile care mai participă (ACTIVITATE_GRUPA / ORA_GRUPA).
    legate: tuple[int, ...] = ()
    #: Ceilalți profesori (ACTIVITATE_PROFESOR / ORA_PROFESOR): (profesor, săptămâni).
    coprofesori: tuple[tuple[int, str | None], ...] = ()


def _elemente(db: Session, id_perioada: int) -> list[Element]:
    acts = list(db.scalars(select(Activitate).where(Activitate.id_perioada == id_perioada)))
    if acts:
        legate: dict[int, list[int]] = defaultdict(list)
        for ag in db.scalars(
            select(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_([a.id_activitate for a in acts]))
        ):
            legate[ag.id_activitate].append(ag.id_grupa)
        co = coprofesori_activitati(db, [a.id_activitate for a in acts])
        return [
            Element(
                a.id_materie, a.tip, a.durata, a.tipar, a.saptamani, a.categorie_sala, a.id_sala_fixa, a.id_grupa,
                a.semigrupa, a.id_profesor, tuple(sorted(legate[a.id_activitate])), tuple(co.get(a.id_activitate, [])),
            )
            for a in acts
        ]
    ore = list(db.scalars(select(Ora).where(Ora.id_perioada == id_perioada)))
    legate_ora: dict[int, list[int]] = defaultdict(list)
    for og in db.scalars(select(OraGrupa).where(OraGrupa.id_ora.in_([o.id_ora for o in ore] or [-1]))):
        legate_ora[og.id_ora].append(og.id_grupa)
    sali = {s.id_sala: s for s in db.scalars(select(Sala))}
    co_ore = coprofesori_ore(db, [o.id_ora for o in ore])
    rez = []
    for o in ore:
        # categoria din sala în care s-a ținut, ca la preluarea cerințelor din orar
        s = sali.get(o.id_sala) if o.id_sala else None
        cat = categorie_sala(s) if s else categorie_pentru_tip(o.tip_ora_materie)
        fixa = o.id_sala if s is not None and cat in ("extern", "laborator_specializat") else None
        rez.append(Element(
            o.id_materie, o.tip_ora_materie, _durata(o), "bisaptamanal" if o.frecventa else "saptamanal", o.saptamani,
            cat, fixa, o.id_grupa, o.semigrupa, o.id_profesor, tuple(sorted(legate_ora[o.id_ora])),
            tuple(co_ore.get(o.id_ora, [])),
        ))
    return rez


@dataclass
class LinieNoua:
    linie: CerintaPlan
    echipa: list[int]
    #: (id_grupa, semigrupa) → profesorul din sursă, ca punct de plecare la repartizare.
    profesori: dict[tuple[int, str | None], int] = field(default_factory=dict)
    max_ore: dict[int, int | None] = field(default_factory=dict)
    legate: list[int] = field(default_factory=list)
    coprofesori: list[tuple[int, str | None]] = field(default_factory=list)


def deduce_plan(ier: Ierarhie, elemente: list[Element], id_perioada: int) -> tuple[list[LinieNoua], list[str]]:
    """Liniile de plan dintr-un orar: pe serie când acoperă toate grupele (sau semigrupele) ei,
    altfel pe formațiunea fiecărei activități."""
    avert: list[str] = []
    linii: list[LinieNoua] = []

    def linie(e: Element, formatiune: int, nivel: str) -> CerintaPlan:
        return CerintaPlan(
            id_perioada=id_perioada, id_materie=e.materie, id_formatiune=formatiune, tip=tip_plan(e.tip), nivel=nivel,
            durata=e.durata, tipar=e.tipar, saptamani=e.saptamani,
            categorie_sala=e.categorie if e.categorie and e.categorie != categorie_pentru_tip(e.tip) else None,
            id_sala_fixa=e.sala_fixa,
        )

    # elementele pe grupe (sau semigrupe) dintr-o serie, grupate pe aceeași componentă
    pe_serie: dict[tuple, dict[tuple[int, str | None], list[Element]]] = defaultdict(lambda: defaultdict(list))
    for e in elemente:
        if e.materie is None or e.grupa not in ier.noduri:
            continue
        g = ier.noduri[e.grupa]
        serie = g.parinte if g.parinte in ier.noduri and ier.noduri[g.parinte].tip == "serie" else None
        # cu mai mulți profesori („A / B”) rămâne pe formațiune, cu profesorii ei exacți
        if g.tip == "grupa" and serie is not None and not e.legate and not e.coprofesori:
            nivel = "semigrupa" if e.semigrupa else "grupa"
            cheie = (serie, nivel, e.materie, tip_plan(e.tip), e.durata, e.tipar, e.saptamani, e.categorie, e.sala_fixa)
            pe_serie[cheie][(e.grupa, e.semigrupa)].append(e)
            continue
        l_ = linie(e, e.grupa, "formatiune")
        if e.semigrupa and g.tip == "grupa":
            sg = ier.semigrupa(e.grupa, e.semigrupa)
            if sg is not None:
                l_.id_formatiune = sg
        l_.id_profesor = e.profesor
        linii.append(LinieNoua(
            l_, [], legate=[x for x in e.legate if x in ier.noduri],
            coprofesori=list(e.coprofesori) if e.profesor is not None else [],
        ))

    for cheie, pe_tinta in pe_serie.items():
        serie, nivel = cheie[0], cheie[1]
        tinte_serie: list[tuple[int, str | None]] = []
        for x in grupe_sub(ier, serie):
            if nivel == "grupa":
                tinte_serie.append((x, None))
            else:
                tinte_serie += [
                    (x, sufix_semigrupa(ier.noduri[s])) for s in ier.copii.get(x, []) if ier.noduri[s].tip == "semigrupa"
                ]
        cozi = {t: list(v) for t, v in pe_tinta.items()}
        # câte rânduri complete (o activitate la fiecare țintă a seriei) se pot forma
        while tinte_serie and all(cozi.get(t) for t in tinte_serie):
            alese = {t: cozi[t].pop(0) for t in tinte_serie}
            e0 = next(iter(alese.values()))
            l_ = linie(e0, serie, nivel)
            profi = sorted({e.profesor for e in alese.values() if e.profesor is not None})
            if len(profi) == 1:
                l_.id_profesor = profi[0]
                linii.append(LinieNoua(l_, []))
            else:
                linii.append(
                    LinieNoua(l_, profi, {t: e.profesor for t, e in alese.items() if e.profesor is not None})
                )
        for (grupa, sg), rest in cozi.items():
            for e in rest:
                formatiune = (ier.semigrupa(grupa, sg) or grupa) if sg else grupa
                l_ = linie(e, formatiune, "formatiune")
                l_.id_profesor = e.profesor
                linii.append(LinieNoua(l_, []))
    return linii, avert


def copiaza_plan(db: Session, sursa: Perioada, pid: int, harta: dict[int, int]) -> tuple[list[LinieNoua], list[str]]:
    avert: list[str] = []
    linii = list(db.scalars(select(CerintaPlan).where(CerintaPlan.id_perioada == sursa.id_perioada)))
    echipe: dict[int, list[CerintaProfesor]] = defaultdict(list)
    for cp in db.scalars(select(CerintaProfesor).where(CerintaProfesor.id_cerinta.in_([c.id for c in linii] or [-1]))):
        echipe[cp.id_cerinta].append(cp)
    legate: dict[int, list[int]] = defaultdict(list)
    for cg in db.scalars(select(CerintaGrupa).where(CerintaGrupa.id_cerinta.in_([c.id for c in linii] or [-1]))):
        legate[cg.id_cerinta].append(cg.id_grupa)
    coprofi: dict[int, list[tuple[int, str | None]]] = defaultdict(list)
    for cc in db.scalars(select(CerintaCoprofesor).where(CerintaCoprofesor.id_cerinta.in_([c.id for c in linii] or [-1]))):
        coprofi[cc.id_cerinta].append((cc.id_profesor, cc.saptamani))
    profi_sursa: dict[int, dict[tuple[int, str | None], int]] = defaultdict(dict)
    for a in db.scalars(
        select(Activitate).where(Activitate.id_perioada == sursa.id_perioada, Activitate.id_cerinta.isnot(None))
    ):
        if a.id_profesor is not None and a.id_grupa in harta:
            profi_sursa[a.id_cerinta][(harta[a.id_grupa], a.semigrupa)] = a.id_profesor
    rez: list[LinieNoua] = []
    for c in linii:
        if c.id_formatiune not in harta:
            avert.append(f"linia {c.id}: formațiunea sursă nu are corespondent în anul nou (copiază și structura)")
            continue
        nou = CerintaPlan(
            id_perioada=pid, id_materie=c.id_materie, id_formatiune=harta[c.id_formatiune], tip=c.tip, nivel=c.nivel,
            durata=c.durata, tipar=c.tipar, saptamani=c.saptamani, categorie_sala=c.categorie_sala,
            id_sala_fixa=c.id_sala_fixa, id_profesor=c.id_profesor,
        )
        rez.append(LinieNoua(
            nou, [cp.id_profesor for cp in echipe[c.id]], profi_sursa.get(c.id, {}),
            {cp.id_profesor: cp.max_ore for cp in echipe[c.id]},
            [harta[g] for g in legate[c.id] if g in harta],
            coprofi[c.id] if c.id_profesor is not None else [],
        ))
    return rez, avert


def salveaza_linii(db: Session, pid: int, linii: list[LinieNoua]) -> dict:
    for ln in linii:
        db.add(ln.linie)
    db.flush()
    for ln in linii:
        db.add_all(
            CerintaProfesor(id_cerinta=ln.linie.id, id_profesor=p, max_ore=ln.max_ore.get(p)) for p in sorted(set(ln.echipa))
        )
        db.add_all(
            CerintaGrupa(id_cerinta=ln.linie.id, id_grupa=g) for g in sorted(set(ln.legate) - {ln.linie.id_formatiune})
        )
        db.add_all(
            CerintaCoprofesor(id_cerinta=ln.linie.id, id_profesor=p, saptamani=sapt)
            for p, sapt in dict(ln.coprofesori).items()
            if p != ln.linie.id_profesor
        )
    db.flush()
    exp = expandeaza(db, pid)
    # profesorii din sursă rămân punctul de plecare (nefixați: repartizarea îi poate schimba)
    pe_linie = {ln.linie.id: ln for ln in linii}
    for a in db.scalars(select(Activitate).where(Activitate.id_perioada == pid, Activitate.id_cerinta.isnot(None))):
        ln = pe_linie.get(a.id_cerinta)
        if ln is not None and a.id_profesor is None:
            p = ln.profesori.get((a.id_grupa, a.semigrupa))
            if p is not None and p in ln.echipa:
                a.id_profesor = p
    db.flush()
    return {
        "linii": len(linii),
        "cu_echipa": sum(1 for ln in linii if ln.echipa),
        "activitati": exp.create,
        "avertismente": exp.avertismente,
    }


# ---------------------------------------------------------------- campania


def creeaza_campanie(
    db: Session, an: str, semestru: int, id_sursa: int | None, parti: set[str]
) -> Raport:
    valideaza_an(an)
    if semestru not in (1, 2):
        raise ValueError("semestrul trebuie să fie 1 sau 2")
    necunoscute = parti - set(PARTI)
    if necunoscute:
        raise ValueError(f"părți necunoscute: {', '.join(sorted(necunoscute))}")
    sursa = db.get(Perioada, id_sursa) if id_sursa is not None else None
    if id_sursa is not None and sursa is None:
        raise ValueError("campania sursă nu există")
    if parti and sursa is None:
        raise ValueError("alege campania din care se copiază")

    rap = Raport()
    p = db.scalar(select(Perioada).where(Perioada.an_univ == an, Perioada.semestru == semestru))
    if p is None:
        p = Perioada(an_univ=an, semestru=semestru, implicita=False)
        db.add(p)
        db.flush()
    else:
        rap.creata = False
        if sursa is not None and sursa.id_perioada == p.id_perioada:
            raise ValueError("campania sursă e chiar campania nouă")
        if "cerinte" in parti and db.scalar(
            select(func.count()).select_from(CerintaPlan).where(CerintaPlan.id_perioada == p.id_perioada)
        ):
            raise ValueError(f"{an}, semestrul {semestru} are deja un plan; șterge-l întâi sau nu copia cerințele")
    rap.id_perioada = p.id_perioada
    if sursa is None:
        return rap

    if "structura" in parti:
        if sursa.an_univ == an:
            rap.structura = {"create": 0, "refolosite": 0, "pachete": 0, "acelasi_an": True}
        else:
            _, rap.structura = copiaza_structura(db, sursa.an_univ, an)
    harta = harta_dupa_slug(db, sursa.an_univ, an)

    if "cerinte" in parti:
        are_plan = db.scalar(
            select(func.count()).select_from(CerintaPlan).where(CerintaPlan.id_perioada == sursa.id_perioada)
        )
        if are_plan:
            linii, avert = copiaza_plan(db, sursa, p.id_perioada, harta)
            rap.cerinte["fel"] = "copiat"
        else:
            # deducem pe ierarhia sursei, apoi mutăm formațiunile în anul nou
            linii, avert = deduce_plan(Ierarhie.a_anului(db, sursa.an_univ), _elemente(db, sursa.id_perioada), p.id_perioada)
            rap.cerinte["fel"] = "dedus"
            pastrate = []
            for ln in linii:
                if ln.linie.id_formatiune not in harta:
                    avert.append("o linie dedusă nu are formațiune în anul nou (copiază și structura)")
                    continue
                ln.linie.id_formatiune = harta[ln.linie.id_formatiune]
                ln.profesori = {(harta.get(g, g), sg): pr for (g, sg), pr in ln.profesori.items()}
                pierdute = [g for g in ln.legate if g not in harta]
                if pierdute:
                    avert.append(f"{len(pierdute)} formațiuni legate nu au corespondent în anul nou")
                ln.legate = [harta[g] for g in ln.legate if g in harta]
                pastrate.append(ln)
            linii = pastrate
        rap.cerinte.update(salveaza_linii(db, p.id_perioada, linii))
        rap.avertismente += sorted(set(avert))

    if "disponibilitate" in parti:
        deja = set(db.scalars(select(Disponibilitate.id_profesor).where(Disponibilitate.id_perioada == p.id_perioada)))
        deja |= set(
            db.scalars(select(DisponibilitateStare.id_profesor).where(DisponibilitateStare.id_perioada == p.id_perioada))
        )
        profi: set[int] = set()
        ore = 0
        for d in db.scalars(select(Disponibilitate).where(Disponibilitate.id_perioada == sursa.id_perioada)):
            if d.id_profesor in deja:
                continue
            db.add(Disponibilitate(id_profesor=d.id_profesor, id_perioada=p.id_perioada, zi=d.zi, ora=d.ora, stare=d.stare))
            profi.add(d.id_profesor)
            ore += 1
        for s in db.scalars(select(DisponibilitateStare).where(DisponibilitateStare.id_perioada == sursa.id_perioada)):
            if s.id_profesor not in deja:
                profi.add(s.id_profesor)
        for pr in profi:
            marcheaza(db, pr, p.id_perioada, "copiat")
        rap.disponibilitate = {"profesori": len(profi), "ore": ore, "pastrati": len(deja)}

    if "setari" in parti:
        r = db.scalar(
            select(GenRulare)
            .where(GenRulare.id_perioada == sursa.id_perioada, GenRulare.stare == "terminata")
            .order_by(GenRulare.id.desc())
        )
        if r is None:
            rap.setari = {"copiate": False}
            rap.avertismente.append("campania sursă nu are nicio rulare terminată: setările rămân cele implicite")
        else:
            cfg = {k: v for k, v in json.loads(r.config or "{}").items() if k not in ("vecinatate",)}
            s = db.get(Setare, cheie_setari(p.id_perioada)) or Setare(cheie=cheie_setari(p.id_perioada))
            s.valoare = json.dumps(cfg, ensure_ascii=False)
            db.add(s)
            rap.setari = {"copiate": True, "din_rularea": r.id}
    db.flush()
    return rap


def surse(db: Session) -> list[dict]:
    """Ce are fiecare campanie, ca să alegi din ce copiezi."""
    def numar(model, col) -> dict[int, int]:  # noqa: ANN001
        return dict(db.execute(select(col, func.count()).select_from(model).group_by(col)).all())

    ore = numar(Ora, Ora.id_perioada)
    acts = numar(Activitate, Activitate.id_perioada)
    plan = numar(CerintaPlan, CerintaPlan.id_perioada)
    disp = dict(
        db.execute(
            select(Disponibilitate.id_perioada, func.count(func.distinct(Disponibilitate.id_profesor))).group_by(
                Disponibilitate.id_perioada
            )
        ).all()
    )
    rulari = dict(
        db.execute(
            select(GenRulare.id_perioada, func.count()).where(GenRulare.stare == "terminata").group_by(GenRulare.id_perioada)
        ).all()
    )
    grupe = dict(db.execute(select(Grupa.an_universitar, func.count()).group_by(Grupa.an_universitar)).all())
    return [
        {
            "id": p.id_perioada, "an": p.an_univ, "semestru": p.semestru, "grupe": grupe.get(p.an_univ, 0),
            "ore": ore.get(p.id_perioada, 0), "cerinte": acts.get(p.id_perioada, 0), "plan": plan.get(p.id_perioada, 0),
            "disponibilitate": disp.get(p.id_perioada, 0), "rulari": rulari.get(p.id_perioada, 0),
        }
        for p in db.scalars(select(Perioada).order_by(Perioada.an_univ.desc(), Perioada.semestru.desc()))
    ]

