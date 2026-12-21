"""Campania de tutoriate de test: `python -m app.tutoriate.demo [--reset]`.

1. Dacă semestrul n-are orar, încarcă un orar de test prin importatorul CSV (ca „Încărcare
   orar” din panou): INFO, anii 1–3, câte trei serii (13–15, 23–25, 33–35), două grupe pe serie.
   Dacă orarul există, îl folosește pe acela.
2. Creează campania semestrului în „Recrutare deschisă”, cu poziții pe materiile anului 1 (și una
   din anul 2) și formularul cu motivația și recomandarea.
3. Creează tutori de test (anii 2 și 3, conturi `demo-tutor-*`) cu aplicații complete: răspunsuri,
   materii, disponibilitate; majoritatea acceptați, câțiva în așteptare, unul respins, unul cu
   derogare cerută.

`--reset` șterge întâi campaniile semestrului și conturile de test. Date fictive, doar pentru dev.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

# întâi aplicația: ordinea importurilor admin ↔ tutoriate e cea din app.main
from .. import main as _aplicatia  # noqa: F401
from ..db.engine import sesiune
from ..db.models import (
    AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, FormularIntrebare, Grupa, Ora,
    Perioada, PozitieTutoriat, User,
)
from ..db.vocabular import SLOTURI_TUTORIAT, ZILE_GENERATOR
from ..domain.tutoriate import eligibilitate
from ..importuri.aplica import aplica, perioada
from ..importuri.csv_orar import construieste_plan
from .formular import adauga_intrebari_implicite
from .orar import Ierarhie, materii_din_orar

AN, SEMESTRU = "2026-2027", 1
PREFIX = "demo-tutor-"
SERII = {1: (13, 14, 15), 2: (23, 24, 25), 3: (33, 34, 35)}
MATERII = {
    1: ("Programarea algoritmilor", "Analiza matematica", "Geometrie si algebra liniara", "Logica matematica",
        "Arhitectura sistemelor de calcul"),
    2: ("Baze de date", "Programare orientata pe obiecte", "Tehnici web", "Probabilitati si statistica"),
    3: ("Inteligenta artificiala", "Retele de calculatoare", "Compilatoare"),
}
#: Pozițiile: materia anului 1 (sau 2) → numărul de tutoriate și seriile țintă.
POZITII = {
    "Programarea algoritmilor": (3, "13,14,15"),
    "Analiza matematica": (2, "13,14,15"),  # 2 tutoriate pentru 3 serii
    "Geometrie si algebra liniara": (2, "13,14,15"),
    "Logica matematica": (2, "13,14,15"),
    "Arhitectura sistemelor de calcul": (1, "13"),
    "Baze de date": (2, "23,24,25"),
}
PRENUME = ("Ana", "Andrei", "Bianca", "Cristian", "Diana", "Eduard", "Florina", "George", "Ioana", "Luca", "Maria",
           "Matei", "Natalia", "Ovidiu", "Paula", "Radu", "Sara", "Tudor", "Vlad", "Irina")
NUME = ("Popescu", "Ionescu", "Dumitrescu", "Stan", "Marin", "Georgescu", "Radu", "Toma", "Neagu", "Dinu")
MOTIVATII = (
    "Mi-a plăcut materia și vreau să-i ajut pe cei din anul 1 să treacă mai ușor de început.",
    "Am fost și eu la tutoriate în anul 1 și m-au ajutat mult; vreau să dau mai departe.",
    "Îmi place să explic și învăț și eu mai bine când predau altora.",
)
RECOMANDARI = (
    "Am avut 10 la examen și am ajutat colegii la laborator tot semestrul.",
    "Am fost tutore anul trecut; feedbackul studenților a fost foarte bun.",
    "Profesorul de seminar mă poate recomanda; am rezolvat toate temele suplimentare.",
)


def _csv(r: random.Random) -> str:
    """Orarul de test: cursuri pe serie (rânduri identice pe grupele seriei) și seminare pe grupă."""
    sloturi = [(z, s) for z in ZILE_GENERATOR for s in SLOTURI_TUTORIAT]
    linii = ["formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,tinte"]
    for an, serii in SERII.items():
        for serie in serii:
            grupe = [serie * 10 + 1, serie * 10 + 2]
            cursuri = r.sample(sloturi, len(MATERII[an]))
            for materie, (zi, ora) in zip(MATERII[an], cursuri, strict=True):
                for g in grupe:
                    linii.append(f"INFO Grupa {g},{zi},{ora}-{ora + 2},Profesor {materie[:3]},{materie},curs,,,,Amf.50{an},")
            libere = [x for x in sloturi if x not in cursuri]
            for g in grupe:
                for materie, (zi, ora) in zip(MATERII[an][:3], r.sample(libere, 3), strict=True):
                    linii.append(f"INFO Grupa {g},{zi},{ora}-{ora + 2},Asistent {materie[:3]},{materie},seminar,,,,S-{g},")
    return "\n".join(linii) + "\n"


def orarul(db: Session, r: random.Random) -> Perioada:
    p = perioada(db, AN, SEMESTRU, creeaza=False)
    if p is not None and db.scalar(select(func.count()).select_from(Ora).where(Ora.id_perioada == p.id_perioada)):
        return p
    plan = construieste_plan(_csv(r))
    aplica(db, plan, AN, SEMESTRU, "demo-tutoriate.csv", "demo")
    db.flush()
    p = perioada(db, AN, SEMESTRU, creeaza=False)
    for g in db.scalars(select(Grupa).where(Grupa.an_universitar == AN, Grupa.tip == "grupa")):
        g.nr_studenti = g.nr_studenti or r.randint(22, 30)
    return p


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
    adauga_intrebari_implicite(db, c.id_campanie)
    db.add(FormularIntrebare(id_campanie=c.id_campanie, ordine=3, tip="single", text="Ai mai fost tutore?",
                             obligatorie=False, optiuni=json.dumps(["Da", "Nu"])))
    for m in materii_din_orar(db, c):
        if m.materie in POZITII and m.specializare == "INFO":
            nr, serii = POZITII[m.materie]
            db.add(PozitieTutoriat(id_campanie=c.id_campanie, id_materie=m.id_materie, specializare="INFO",
                                   an_studiu=m.an_studiu, serii=serii, nr_tutoriate=nr))
    c.stare = "recrutare_deschisa"
    db.flush()
    return c


def _disponibilitate(r: random.Random, id_aplicatie: int) -> list[AplicatieDisponibilitate]:
    sloturi = r.sample([(z, s) for z in ZILE_GENERATOR for s in SLOTURI_TUTORIAT], 8)
    return [AplicatieDisponibilitate(id_aplicatie=id_aplicatie, zi=z, slot=s, stare="nu_pot" if i < 5 else "nu_prefer")
            for i, (z, s) in enumerate(sloturi)]


def tutorii(db: Session, c: CampanieTutoriate, r: random.Random) -> int:
    ier = Ierarhie(db, AN)
    pozitii = list(db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie)))
    intrebari = list(db.scalars(select(FormularIntrebare).where(FormularIntrebare.id_campanie == c.id_campanie)
                                .order_by(FormularIntrebare.ordine)))
    grupe = [g for g in ier.grupe.values() if g.tip == "grupa" and g.specializare == "INFO" and g.an_studiu in (1, 2, 3)]
    tutori = [g for g in grupe if g.an_studiu in (2, 3)] * 3
    r.shuffle(tutori)
    tutori = tutori[:30] + [next(g for g in grupe if g.an_studiu == 1)]  # ultimul: anul 1, cere derogare
    acum = datetime.now()
    for i, g in enumerate(tutori, start=1):
        u = User(nume=f"{r.choice(PRENUME)} {r.choice(NUME)}", email=f"tutor{i:02d}@demo.invalid",
                 sso_sub=f"{PREFIX}{i:02d}", id_grupa=g.id_grupa)
        db.add(u)
        db.flush()
        derogare = g.an_studiu == 1
        stare = "in_asteptare" if derogare or i % 9 == 0 else "respins" if i == 7 else "acceptat"
        raspunsuri = {str(intrebari[0].id_intrebare): r.choice(MOTIVATII), str(intrebari[1].id_intrebare): r.choice(RECOMANDARI)}
        if len(intrebari) > 2:
            raspunsuri[str(intrebari[2].id_intrebare)] = r.choice(["Da", "Nu"])
        a = AplicatieTutoriat(id_campanie=c.id_campanie, id_user=u.id, raspunsuri=json.dumps(raspunsuri, ensure_ascii=False),
                              stare=stare, eligibil=True, derogare_ceruta=derogare, creat_la=acum, modificat_la=acum)
        db.add(a)
        db.flush()
        alese = [p for p in pozitii if eligibilitate(g.an_studiu, g.specializare, p.an_studiu, p.specializare)[0]]
        alese = r.sample(alese, min(len(alese), r.randint(2, 3))) if alese else pozitii[:1]
        for p in alese:
            ok, _ = eligibilitate(g.an_studiu, g.specializare, p.an_studiu, p.specializare)
            db.add(AplicatieMaterie(id_aplicatie=a.id_aplicatie, id_pozitie=p.id_pozitie, eligibil=ok,
                                    stare_derogare=None if ok else "ceruta", fortat=False, alocat=False,
                                    justificare=None if ok else "Am luat 10 la materie și am ajutat colegii la seminar."))
        a.eligibil = all(eligibilitate(g.an_studiu, g.specializare, p.an_studiu, p.specializare)[0] for p in alese)
        db.add_all(_disponibilitate(r, a.id_aplicatie))
    return len(tutori)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reset", action="store_true", help="șterge campaniile semestrului și conturile de test")
    ap.add_argument("--samanta", type=int, default=2026)
    args = ap.parse_args()
    r = random.Random(args.samanta)
    with sesiune() as db:
        if args.reset:
            reset(db)
        orarul(db, r)
        c = campania(db)
        n = tutorii(db, c, r)
        db.commit()
        pozitii = db.scalar(select(func.count()).select_from(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))
        print(f"Campania {c.an_univ}, semestrul {c.semestru} (id {c.id_campanie}): {pozitii} poziții, {n} aplicații de test.")


if __name__ == "__main__":
    main()
