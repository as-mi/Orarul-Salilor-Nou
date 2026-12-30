"""Instanța de planificare din bază și rezultatul ei în forma API-ului.

Candidații unei poziții = aplicanții acceptați care au ales-o și pot fi alocați pe ea (eligibili,
forțați sau cu derogarea aprobată); solverul face repartiția. Cei alocați de mână sunt obligatorii
(țin măcar o ședință). Disponibilitatea vine din aplicație, orele obligatorii din „Orarul meu”, iar
seria din grupa tutorului (Seria 23 → cheia „INFO|3”, ca Seria 13). Grupele țintă = grupele
seriilor țintă ale poziției, cu NR_STUDENTI (1 când lipsește), orele și seria lor."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, Grupa, Materie, PozitieTutoriat, User,
)
from ..db.vocabular import (
    DURATA_SLOT_TUTORIAT, MAX_TUTORI_PE_TUTORIAT, SLOTURI_TUTORIAT, SPECIALIZARI_COMUNE, ZILE_GENERATOR,
)
from ..domain.tutoriate import poate_fi_alocat, prieteni_din_json, serii_lista
from . import schema as s
from .clasament import ordinea_candidatilor
from .orar import Ierarhie, Serie, orarul_contului, orarul_grupei, perioada_campaniei, sloturi_ocupate
from .planificare import Acoperire, GrupaTinta, Instanta, Pozitie, Rezultat, Sedinta, Tutor, inceputuri_atinse
from .rezerve import propune
from .sali import sali_libere


def _sloturi(activitati: list[dict]) -> frozenset:
    return frozenset(sloturi_ocupate(activitati, ZILE_GENERATOR, SLOTURI_TUTORIAT, DURATA_SLOT_TUTORIAT))


def cheie_serie(s: Serie | None) -> str | None:
    """Seria fără an: „INFO|3” pentru Seria 13, 23 sau 33."""
    return f"{s.specializare}|{s.numar[-1]}" if s else None


def candidati(
    db: Session, id_campanie: int,
) -> tuple[dict[int, list[int]], dict[int, list[int]], dict[int, int], dict[int, set[int]]]:
    """Pe fiecare poziție: candidații și cei alocați de mână; aplicația fiecărui tutor; pe poziție,
    tutorii care au nevoie de laborator pentru materie."""
    cand: dict[int, list[int]] = defaultdict(list)
    obligatorii: dict[int, list[int]] = defaultdict(list)
    aplicatii: dict[int, int] = {}
    laborator: dict[int, set[int]] = defaultdict(set)
    for am, id_user, id_ap in db.execute(
        select(AplicatieMaterie, AplicatieTutoriat.id_user, AplicatieTutoriat.id_aplicatie)
        .join(AplicatieTutoriat, AplicatieTutoriat.id_aplicatie == AplicatieMaterie.id_aplicatie)
        .where(AplicatieTutoriat.id_campanie == id_campanie, AplicatieTutoriat.stare == "acceptat",
               or_(AplicatieMaterie.decizie.is_(None), AplicatieMaterie.decizie != "respins"))
    ):
        if not poate_fi_alocat(bool(am.eligibil), bool(am.fortat), am.stare_derogare):
            continue
        cand[am.id_pozitie].append(id_user)
        if am.alocat:
            obligatorii[am.id_pozitie].append(id_user)
        if am.tip_sala == "laborator":
            laborator[am.id_pozitie].add(id_user)
        aplicatii[id_user] = id_ap
    return cand, obligatorii, aplicatii, laborator


def _prieteni(db: Session, aplicatii: dict[int, int]) -> dict[int, frozenset[int]]:
    """Prietenii ceruți de fiecare tutor, găsiți după emailul de contact sau al contului
    printre ceilalți candidați (cei care n-au aplicat sau n-au fost acceptați nu contează)."""
    dupa_email: dict[str, int] = {}
    cereri: dict[int, list[str]] = {}
    for id_user, id_ap in aplicatii.items():
        a, u = db.get(AplicatieTutoriat, id_ap), db.get(User, id_user)
        for e in (a.email_contact, u.email if u else None):
            if e:
                dupa_email[e.strip().lower()] = id_user
        cereri[id_user] = prieteni_din_json(a.prieteni)
    return {uid: frozenset(dupa_email[e] for e in emailuri if dupa_email.get(e, uid) != uid)
            for uid, emailuri in cereri.items()}


def incarca_instanta(db: Session, c: CampanieTutoriate, fixate: list[Sedinta] | None = None) -> Instanta:
    p = perioada_campaniei(db, c)
    ier = Ierarhie(db, c.an_univ)
    cand, obligatorii, aplicatii, laborator = candidati(db, c.id_campanie)
    clasament = ordinea_candidatilor(db, c)
    prieteni = _prieteni(db, aplicatii)

    tutori: dict[int, Tutor] = {}
    for id_user, id_ap in aplicatii.items():
        u, a = db.get(User, id_user), db.get(AplicatieTutoriat, id_ap)
        # disponibilitatea e pe ore; un tutoriat (2 ore) nu poate dacă atinge o oră „Nu pot”
        nu_pot, nu_prefer = set(), set()
        for d in db.scalars(select(AplicatieDisponibilitate).where(AplicatieDisponibilitate.id_aplicatie == id_ap)):
            (nu_pot if d.stare == "nu_pot" else nu_prefer).add((d.zi, d.slot))
        nu_pot = inceputuri_atinse(nu_pot, SLOTURI_TUTORIAT, DURATA_SLOT_TUTORIAT)
        nu_prefer = inceputuri_atinse(nu_prefer, SLOTURI_TUTORIAT, DURATA_SLOT_TUTORIAT) - nu_pot
        id_grupa = a.id_grupa or u.id_grupa
        serie = ier.serie(id_grupa) if id_grupa else None
        # orele obligatorii ale tutorelui: „Orarul meu” al lui, ca în aplicație; dacă a ales în
        # formular altă grupă decât cea din „Orarul meu”, orarul acelei grupe
        alta = a.id_grupa is not None and a.id_grupa != u.id_grupa and a.id_grupa in ier.grupe
        ore = (orarul_grupei(db, p, ier.grupe[a.id_grupa]) if alta else orarul_contului(db, p, u)) if p else []
        tutori[id_user] = Tutor(id_user, f"{u.nume} ({serie.numar})" if serie else u.nume, frozenset(nu_pot),
                                frozenset(nu_prefer), _sloturi(ore) if p else frozenset(),
                                serie=cheie_serie(serie), ore_practica=a.ore_practica or 0,
                                prieteni=prieteni.get(id_user, frozenset()), engleza=bool(a.preda_engleza))

    pozitii = []
    for poz, materie in db.execute(
        select(PozitieTutoriat, Materie.nume).join(Materie, Materie.id_materie == PozitieTutoriat.id_materie)
        .where(PozitieTutoriat.id_campanie == c.id_campanie).order_by(PozitieTutoriat.id_pozitie)
    ):
        serii = set(serii_lista(poz.serii))
        grupe = [
            (g, serie) for serie in ier.serii(poz.specializare, poz.an_studiu) if serie.numar in serii
            for g in ier.grupe_din_serie(serie.id_grupa)
        ]
        pozitii.append(Pozitie(
            poz.id_pozitie, materie, poz.nr_tutoriate, tuple(sorted(set(cand.get(poz.id_pozitie, [])))),
            # orarul grupei, ca pe pagina ei (toate semigrupele: conflictul cu oricare contează)
            tuple(GrupaTinta(g.id_grupa, g.nume, g.nr_studenti or 1, _sloturi(orarul_grupei(db, p, g)) if p else frozenset(),
                             serie=cheie_serie(serie), engleza=serie.din_orar in SPECIALIZARI_COMUNE)
                  for g, serie in grupe),
            obligatorii=tuple(sorted(set(obligatorii.get(poz.id_pozitie, [])))),
            laborator=frozenset(laborator.get(poz.id_pozitie, set())),
            ordine=tuple(t for t in clasament.get(poz.id_pozitie, []) if t in set(cand.get(poz.id_pozitie, []))),
        ))
    return Instanta(ZILE_GENERATOR, SLOTURI_TUTORIAT, pozitii, tutori, fixate=list(fixate or []),
                    sali=sali_libere(db, p, c), max_tutori=MAX_TUTORI_PE_TUTORIAT, durata=DURATA_SLOT_TUTORIAT)


def ca_acoperire(a: Acoperire) -> s.AcoperireMaterie:
    return s.AcoperireMaterie(id_pozitie=a.id_pozitie, materie=a.materie, nr_tutoriate=a.nr_tutoriate, procent=a.procent,
                              grupe_neacoperite=a.grupe_neacoperite, de_gestionat=a.de_gestionat, motiv=a.motiv)


def ca_sedinte(inst: Instanta, sedinte: list[Sedinta], fixate: set[tuple[int, int, str, int]]) -> list[s.Sedinta]:
    pozitii = {p.id: p for p in inst.pozitii}
    rez = []
    for x in sedinte:
        p, t = pozitii.get(x.id_pozitie), inst.tutori.get(x.id_tutor)
        rez.append(s.Sedinta(
            id_pozitie=x.id_pozitie, materie=p.materie if p else "?", id_tutor=x.id_tutor, tutor=t.nume if t else "?",
            zi=x.zi, slot=x.slot, fixata=(x.id_pozitie, x.id_tutor, x.zi, x.slot) in fixate,
            conflicte=sum(1 for g in (p.grupe if p else ()) if (x.zi, x.slot) in g.ocupat),
        ))
    return rez


def ca_tutoriate(inst: Instanta, sedinte: list[Sedinta]) -> list[s.TutoriatPropus]:
    """Tutoriatele propunerii, cu tutorii, tipul sălii și variantele de rezervă."""
    pozitii = {p.id: p for p in inst.pozitii}
    return [
        s.TutoriatPropus(
            id_pozitie=t.id_pozitie, materie=pozitii[t.id_pozitie].materie if t.id_pozitie in pozitii else "?",
            zi=t.zi, slot=t.slot, id_tutori=list(t.tutori),
            tutori=[inst.tutori[x].nume if x in inst.tutori else "?" for x in t.tutori], tip_sala=t.tip_sala,
            rezerve=[s.Varianta(zi=v.zi, slot=v.slot, grupe_pierdute=list(v.grupe_pierdute)) for v in t.rezerve],
        )
        for t in propune(inst, sedinte)
    ]


def ca_rezultat(inst: Instanta, r: Rezultat) -> s.RezultatPlanificare:
    fixate = {(f.id_pozitie, f.id_tutor, f.zi, f.slot) for f in inst.fixate}
    return s.RezultatPlanificare(
        fezabil=r.fezabil, sedinte=ca_sedinte(inst, r.sedinte, fixate), penalizare=r.penalizare,
        acoperire=[ca_acoperire(a) for a in r.acoperire], mesaj=r.mesaj, tutoriate=ca_tutoriate(inst, r.sedinte),
    )


def grupa_nume(db: Session, id_grupa: int | None) -> str | None:
    g = db.get(Grupa, id_grupa) if id_grupa else None
    return g.nume if g else None
