"""Campania de tutoriate de test: `python -m app.tutoriate.demo [--reset]`.

Folosește orarul real al semestrului 2026-2027/1 (citit de pe site-ul FMI sau încărcat din
panou); fără orar, se oprește. Creează campania în „Recrutare deschisă”, cu:
- poziții pe materiile reale ale anilor 1 și 2 (fără educație fizică, limbi străine și practică),
  cu numărul de tutoriate permis de specializare (2 la INFO, 1 la MATE și CTI);
- formularul cu motivația și recomandarea;
- tutori de test din anii mai mari ai aceleiași specializări (conturi `demo-tutor-*`, emailuri
  `.invalid`), cu aplicații complete: note, sala cerută, contact, ore de practică, câteva perechi
  de prieteni și disponibilitate; aproape toți acceptați, câțiva în așteptare, unul respins.

`--reset` șterge întâi campaniile semestrului și conturile de test. Date fictive, doar pentru dev.
"""
from __future__ import annotations

import argparse
import json
import random
import unicodedata
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

# întâi aplicația: ordinea importurilor admin ↔ tutoriate e cea din app.main
from .. import main as _aplicatia  # noqa: F401
from ..db.engine import sesiune
from ..db.models import (
    AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, CertificatTutor, FormularIntrebare, Grupa,
    Materie,
    PozitieTutoriat, User,
)
from ..db.vocabular import ORE_DISPONIBILITATE, ZILE_GENERATOR
from ..domain.tutoriate import are_tutoriate, e_master, eligibilitate, intreaba_engleza, max_tutoriate, serii_text
from .aplicare import profesorii_materiilor
from .formular import adauga_intrebari_implicite
from .orar import MaterieDinOrar, materii_din_orar, perioada_campaniei

AN, SEMESTRU = "2026-2027", 1
#: Un PDF minimal, drept certificat de engleză al tutorilor de test care predau la INFO-EN.
CERTIFICAT_DEMO = b"%PDF-1.4\n% certificat de test (demo), nivel B2\n%%EOF\n"
PREFIX = "demo-tutor-"
#: Materiile fără tutoriate (după nume, fără diacritice): sportul, limbile, practica, modulul
#: pedagogic, cursul de aducere la nivel, programarea competitivă și opționalele.
FARA_TUTORIAT = ("educatie fizica", "sport", "limba ", "engleza", "franceza", "germana", "practica", "facultativ",
                 "psih", "pedagog", "aducerenivel", "competitiv", "(lab+")
PREFIXE_OPTIONAL = ("opt",)
#: Materiile la care tutorii cer de obicei laborator.
CU_LABORATOR = ("prog", "algoritm", "algprogr", "baze de date", "bd", "web", "sistoper", "sisteme de operare", "calculatoare",
                "retele", "struct", "poo", "c++", "softmatem", "tools&techn")
#: Câți candidați primește fiecare poziție, peste numărul de tutoriate.
CANDIDATI_IN_PLUS = 2
PRENUME = ("Ana", "Andrei", "Bianca", "Cristian", "Diana", "Eduard", "Florina", "George", "Ioana", "Luca", "Maria",
           "Matei", "Natalia", "Ovidiu", "Paula", "Radu", "Sara", "Tudor", "Vlad", "Irina")
NUME = ("Popescu", "Ionescu", "Dumitrescu", "Stan", "Marin", "Georgescu", "Radu", "Toma", "Neagu", "Dinu")
MOTIVATII = (
    "Mi-a plăcut materia și vreau să-i ajut pe cei din anii mici să treacă mai ușor de început.",
    "Am fost și eu la tutoriate și m-au ajutat mult; vreau să dau mai departe.",
    "Îmi place să explic și învăț și eu mai bine când predau altora.",
)
RECOMANDARI = (
    "Am avut nota maximă la examen și am ajutat colegii la seminar tot semestrul.",
    "Am fost tutore anul trecut; feedbackul studenților a fost foarte bun.",
    "Asistentul de seminar mă poate recomanda; am rezolvat toate temele suplimentare.",
)


def _simplu(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def cu_tutoriat(m: MaterieDinOrar) -> bool:
    nume = _simplu(m.materie)
    return are_tutoriate(m.an_studiu, m.specializare) and not any(x in nume for x in FARA_TUTORIAT) and not nume.startswith(PREFIXE_OPTIONAL)


def reset(db: Session) -> None:
    db.execute(delete(CampanieTutoriate).where(CampanieTutoriate.an_univ == AN, CampanieTutoriate.semestru == SEMESTRU))
    db.execute(delete(User).where(User.sso_sub.like(f"{PREFIX}%")))
    db.flush()


def campania(db: Session) -> CampanieTutoriate:
    if db.scalar(select(CampanieTutoriate.id_campanie).where(
        CampanieTutoriate.an_univ == AN, CampanieTutoriate.semestru == SEMESTRU,
        CampanieTutoriate.stare != "sesiune_incheiata",
    )) is not None:
        raise SystemExit("Semestrul are deja o campanie neîncheiată. Rulează cu --reset ca s-o înlocuiești.")
    c = CampanieTutoriate(an_univ=AN, semestru=SEMESTRU, creat_de="demo", creat_la=datetime.now())
    db.add(c)
    db.flush()
    if perioada_campaniei(db, c) is None:
        raise SystemExit(f"{AN}, semestrul {SEMESTRU} nu are orar: citește-l de pe site-ul FMI sau încarcă-l din panou.")
    adauga_intrebari_implicite(db, c.id_campanie)
    for m in materii_din_orar(db, c):
        if cu_tutoriat(m):
            db.add(PozitieTutoriat(id_campanie=c.id_campanie, id_materie=m.id_materie, specializare=m.specializare,
                                   an_studiu=m.an_studiu, serii=serii_text(sorted(m.serii)),
                                   nr_tutoriate=max_tutoriate(m.specializare)))
    c.stare = "recrutare_deschisa"
    db.flush()
    return c


def _disponibilitate(r: random.Random, id_aplicatie: int) -> list[AplicatieDisponibilitate]:
    sloturi = r.sample([(z, s) for z in ZILE_GENERATOR for s in ORE_DISPONIBILITATE], 12)
    return [AplicatieDisponibilitate(id_aplicatie=id_aplicatie, zi=z, slot=s, stare="nu_pot" if i < 4 else "nu_prefer")
            for i, (z, s) in enumerate(sloturi)]


def _grupe_tutori(db: Session) -> list[Grupa]:
    grupe = db.scalars(select(Grupa).where(Grupa.an_universitar == AN, Grupa.tip == "grupa", Grupa.an_studiu >= 2))
    return [g for g in grupe if not e_master(g.nume)]  # masteranzii nu țin tutoriate


def _alege(r: random.Random, pozitii: list[PozitieTutoriat], grupe: list[Grupa]) -> list[tuple[Grupa, list[PozitieTutoriat]]]:
    """Tutorii (grupa fiecăruia și materiile alese), până când fiecare poziție are destui candidați."""
    alese: list[tuple[Grupa, list[PozitieTutoriat]]] = []
    numar: dict[int, int] = {p.id_pozitie: 0 for p in pozitii}
    for p in sorted(pozitii, key=lambda p: (p.specializare, p.an_studiu, p.id_pozitie)):
        bune = [g for g in grupe if eligibilitate(g.an_studiu, g.specializare, p.an_studiu, p.specializare)[0]]
        while bune and numar[p.id_pozitie] < p.nr_tutoriate + CANDIDATI_IN_PLUS:
            g = r.choice(bune)
            altele = [q for q in pozitii if q is not p and eligibilitate(g.an_studiu, g.specializare, q.an_studiu, q.specializare)[0]]
            lista = [p, *r.sample(altele, min(len(altele), r.randint(0, 2)))]
            for q in lista:
                numar[q.id_pozitie] += 1
            alese.append((g, lista))
    return alese


def tutorii(db: Session, c: CampanieTutoriate, r: random.Random) -> int:
    pozitii = list(db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie)))
    intrebari = list(db.scalars(select(FormularIntrebare).where(FormularIntrebare.id_campanie == c.id_campanie)
                                .order_by(FormularIntrebare.ordine)))
    nume_materie = {m.id_materie: m.nume for m in db.scalars(select(Materie))}
    alese = _alege(r, pozitii, _grupe_tutori(db))
    profesori = profesorii_materiilor(db, c, {p.id_materie for p in pozitii})
    acum = datetime.now()
    emailuri = [f"tutor{i:03d}@demo.invalid" for i in range(1, len(alese) + 1)]
    for i, (g, lista) in enumerate(alese, start=1):
        u = User(nume=f"{r.choice(PRENUME)} {r.choice(NUME)}", email=emailuri[i - 1], sso_sub=f"{PREFIX}{i:03d}",
                 id_grupa=g.id_grupa)
        db.add(u)
        db.flush()
        # din 4 în 4, câte o pereche de prieteni (tutorul de dinainte, dacă există)
        prieteni = [emailuri[i - 2]] if i % 4 == 0 and i > 1 else []
        stare = "respins" if i == 7 else "in_asteptare" if i % 11 == 0 else "acceptat"
        raspunsuri = {str(intrebari[0].id_intrebare): r.choice(MOTIVATII), str(intrebari[1].id_intrebare): r.choice(RECOMANDARI)}
        a = AplicatieTutoriat(
            id_campanie=c.id_campanie, id_user=u.id, raspunsuri=json.dumps(raspunsuri, ensure_ascii=False), stare=stare,
            eligibil=True, derogare_ceruta=False, creat_la=acum, modificat_la=acum, id_grupa=g.id_grupa,
            punctaj=None if i % 5 == 0 else 5 + i % 6,
            telefon=f"07{r.randint(20, 79)} {r.randint(100, 999)} {r.randint(100, 999)}", email_contact=None,
            ore_practica=r.choice((0, 10, 20, 40, 60, 80)), prieteni=json.dumps(prieteni),
            preda_engleza=intreaba_engleza(g.specializare, g.an_studiu) and i % 3 == 0,
        )
        db.add(a)
        db.flush()
        if a.preda_engleza:
            db.add(CertificatTutor(id_campanie=c.id_campanie, id_user=u.id, nume="certificat-B2.pdf",
                                   tip_mime="application/pdf", marime=len(CERTIFICAT_DEMO), date=CERTIFICAT_DEMO,
                                   incarcat_la=acum))
        for p in lista:
            lab = any(x in _simplu(nume_materie.get(p.id_materie, "")) for x in CU_LABORATOR)
            db.add(AplicatieMaterie(id_aplicatie=a.id_aplicatie, id_pozitie=p.id_pozitie, eligibil=True, fortat=False,
                                    alocat=False, nota_obtinuta=r.choice((8, 8.5, 9, 9.5, 10)),
                                    tip_sala="laborator" if lab else "seminar",
                                    profesor=r.choice(profesori.get(p.id_materie) or ["Profesorul de curs"])))
        db.add_all(_disponibilitate(r, a.id_aplicatie))
    return len(alese)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reset", action="store_true", help="șterge campaniile semestrului și conturile de test")
    ap.add_argument("--samanta", type=int, default=2026)
    args = ap.parse_args()
    r = random.Random(args.samanta)
    with sesiune() as db:
        if args.reset:
            reset(db)
        c = campania(db)
        n = tutorii(db, c, r)
        db.commit()
        pozitii = db.scalar(select(func.count()).select_from(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))
        print(f"Campania {c.an_univ}, semestrul {c.semestru} (id {c.id_campanie}): {pozitii} poziții, {n} aplicații de test.")


if __name__ == "__main__":
    main()
