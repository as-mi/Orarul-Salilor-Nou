"""Înscrierea tutorilor: `/api/tutoriate/aplica` (#24).

Formularul cere cont și grupa studentului (din anul campaniei; propusă cea din „Orarul meu”);
se trimite doar cât recrutarea e deschisă. A doua trimitere actualizează aplicația."""
from __future__ import annotations

import json
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..conturi import asigura_cont
from ..db.engine import get_db
from ..db.models import (
    AplicatieDisponibilitate, AplicatieMaterie, AplicatieTutoriat, CampanieTutoriate, Grupa, Materie, Ora, OraProfesor,
    PozitieTutoriat, Profesor, User,
)
from ..db.vocabular import MAX_PRIETENI_TUTOR, ORE_DISPONIBILITATE, ORE_PRACTICA_MAX_GENERAL, ZILE_GENERATOR
from ..domain.tutoriate import (
    accepta_aplicatii, e_master, eligibilitate, intreaba_engleza, ore_practica_maxime, prieteni_din_json,
    stare_la_materie,
)
from . import schema as s
from .campanie import descrie_campanie
from .certificat import certificatul, descrie
from .deps import cont_conectat
from .formular import descrie_intrebare, intrebari_campaniei
from .orar import orarul_contului, orarul_grupei, perioada_campaniei, sloturi_ocupate

router = APIRouter()


def campania_curenta(db: Session) -> CampanieTutoriate | None:
    """Campania la care se aplică: cea cu recrutarea deschisă, altfel cea mai recentă neîncheiată."""
    ordine = (CampanieTutoriate.an_univ.desc(), CampanieTutoriate.semestru.desc(), CampanieTutoriate.id_campanie.desc())
    deschisa = db.scalar(select(CampanieTutoriate).where(CampanieTutoriate.stare == "recrutare_deschisa").order_by(*ordine).limit(1))
    return deschisa or db.scalar(
        select(CampanieTutoriate).where(CampanieTutoriate.stare != "sesiune_incheiata").order_by(*ordine).limit(1)
    )


def grupa_in_campanie(db: Session, u: User, c: CampanieTutoriate) -> Grupa | None:
    """Grupa salvată pe cont, dacă e din anul campaniei."""
    return grupa_valida(db, c, u.id_grupa)


def grupa_valida(db: Session, c: CampanieTutoriate, id_grupa: int | None) -> Grupa | None:
    """O grupă (nivelul `grupa`) din anul campaniei, sau None."""
    g = db.get(Grupa, id_grupa) if id_grupa else None
    return g if g is not None and g.an_universitar == c.an_univ and g.tip == "grupa" else None


def grupa_aplicantului(db: Session, u: User, c: CampanieTutoriate, a: AplicatieTutoriat | None) -> Grupa | None:
    """Grupa unui aplicant: cea aleasă în formular, altfel cea din „Orarul meu”."""
    return (grupa_valida(db, c, a.id_grupa) if a and a.id_grupa else None) or grupa_in_campanie(db, u, c)


#: De ce nu poate ține tutoriate un student din anul 1 (#49, #63).
MOTIV_ANUL_1 = ("Din anul 1 nu poți ține tutoriate încă: tutorii țin doar la anii mai mici din domeniul lor. "
                "Te așteptăm de anul viitor!")


def grupe_de_ales(db: Session, c: CampanieTutoriate) -> list[s.GrupaOptiune]:
    """Grupele din care alege un student: licența, anul campaniei, fără anul 1 (n-are ani mai mici
    de învățat, #63) și fără master (nu ține tutoriate)."""
    grupe = db.scalars(select(Grupa).where(Grupa.an_universitar == c.an_univ, Grupa.tip == "grupa").order_by(Grupa.nume))
    return [s.GrupaOptiune(id=g.id_grupa, nume=g.nume) for g in grupe if not e_master(g.nume) and g.an_studiu != 1]


def profesorii_materiilor(db: Session, c: CampanieTutoriate, id_materii: set[int]) -> dict[int, list[str]]:
    """Cine predă fiecare materie în orarul semestrului (titularii și profesorii în plus)."""
    p = perioada_campaniei(db, c)
    if p is None or not id_materii:
        return {}
    rez: dict[int, set[str]] = {}
    titulari = select(Ora.id_materie, Profesor.nume).join(Profesor, Profesor.id_profesor == Ora.id_profesor)
    in_plus = (select(Ora.id_materie, Profesor.nume).join(OraProfesor, OraProfesor.id_ora == Ora.id_ora)
               .join(Profesor, Profesor.id_profesor == OraProfesor.id_profesor))
    for q in (titulari, in_plus):
        for id_m, nume in db.execute(q.where(Ora.id_perioada == p.id_perioada, Ora.id_materie.in_(id_materii))):
            rez.setdefault(id_m, set()).add(nume)
    return {k: sorted(v) for k, v in rez.items()}


def _materii(db: Session, a: AplicatieTutoriat) -> list[s.MaterieAplicatie]:
    randuri = db.execute(
        select(AplicatieMaterie, Materie.nume)
        .join(PozitieTutoriat, PozitieTutoriat.id_pozitie == AplicatieMaterie.id_pozitie)
        .join(Materie, Materie.id_materie == PozitieTutoriat.id_materie)
        .where(AplicatieMaterie.id_aplicatie == a.id_aplicatie)
        .order_by(Materie.nume)
    )
    return [
        s.MaterieAplicatie(id_pozitie=m.id_pozitie, materie=nume, eligibil=m.eligibil, stare_derogare=m.stare_derogare,
                           justificare=m.justificare, fortat=m.fortat, alocat=m.alocat, nota_obtinuta=m.nota_obtinuta,
                           tip_sala=m.tip_sala, profesor=m.profesor, decizie=m.decizie,
                           stare=stare_la_materie(a.stare, m.decizie))
        for m, nume in randuri
    ]


def disponibilitate(db: Session, a: AplicatieTutoriat) -> list[s.SlotDisponibilitate]:
    randuri = db.scalars(select(AplicatieDisponibilitate).where(AplicatieDisponibilitate.id_aplicatie == a.id_aplicatie))
    return sorted(
        (s.SlotDisponibilitate(zi=d.zi, slot=d.slot, stare=d.stare) for d in randuri),
        key=lambda d: (ZILE_GENERATOR.index(d.zi), d.slot),
    )


def raspunsuri(a: AplicatieTutoriat) -> dict[str, str | list[str]]:
    try:
        r = json.loads(a.raspunsuri or "{}")
    except ValueError:
        return {}
    return r if isinstance(r, dict) else {}


def prieteni(a: AplicatieTutoriat) -> list[str]:
    return prieteni_din_json(a.prieteni)


def contact(db: Session, a: AplicatieTutoriat) -> dict:
    return dict(telefon=a.telefon, email_contact=a.email_contact, ore_practica=a.ore_practica, prieteni=prieteni(a),
                preda_engleza=a.preda_engleza, certificat=descrie(certificatul(db, a.id_campanie, a.id_user)))


def descrie_aplicatia_mea(db: Session, a: AplicatieTutoriat) -> s.AplicatieMea:
    return s.AplicatieMea(
        id=a.id_aplicatie, stare=a.stare, raspunsuri=raspunsuri(a), materii=_materii(db, a),
        disponibilitate=disponibilitate(db, a), modificat_la=a.modificat_la, **contact(db, a),
    )


def prietenii_curati(primiti: list[str], u: User, email_contact: str) -> list[str]:
    """Emailurile prietenilor: fără spații, cu litere mici, fără dubluri și fără al tău."""
    ale_mele = {e.lower() for e in (u.email, email_contact) if e}
    rez: list[str] = []
    for e in (x.strip().lower() for x in primiti):
        if not e:
            continue
        if not re.fullmatch(s.RE_EMAIL, e):
            raise HTTPException(422, f"prietenii: „{e}” nu e un email")
        if e not in ale_mele and e not in rez:
            rez.append(e)
    return rez[:MAX_PRIETENI_TUTOR]


def orarul_aplicantului(db: Session, c: CampanieTutoriate, u: User, g: Grupa) -> list[dict]:
    """Orarul din semestrul campaniei: „Orarul meu” al contului dacă grupa aleasă e a lui, altfel
    orarul grupei (activitățile, ca în API-ul public)."""
    p = perioada_campaniei(db, c)
    if p is None:
        return []
    return orarul_contului(db, p, u) if g.id_grupa == u.id_grupa else orarul_grupei(db, p, g)


def ocupate_de_orar(db: Session, c: CampanieTutoriate, u: User, g: Grupa, ore: list[dict] | None = None) -> list[s.SlotDisponibilitate]:
    """Orele ocupate de orarul aplicantului (vezi `orarul_aplicantului`)."""
    ore = orarul_aplicantului(db, c, u, g) if ore is None else ore
    ocupate = sloturi_ocupate(ore, ZILE_GENERATOR, ORE_DISPONIBILITATE, 1)
    return [s.SlotDisponibilitate(zi=zi, slot=slot, stare="nu_pot")
            for zi, slot in sorted(ocupate, key=lambda x: (ZILE_GENERATOR.index(x[0]), x[1]))]


def pozitii_publice(db: Session, c: CampanieTutoriate, g: Grupa | None) -> list[s.PozitiePublica]:
    """Pozițiile campaniei la care contul poate ține tutoriat (vezi `eligibilitate_pozitie`):
    anii strict mai mici, în domeniul lui (INFO-EN e la comun cu INFO)."""
    randuri = db.execute(
        select(PozitieTutoriat, Materie.nume).join(Materie, Materie.id_materie == PozitieTutoriat.id_materie)
        .where(PozitieTutoriat.id_campanie == c.id_campanie)
        .order_by(PozitieTutoriat.specializare, PozitieTutoriat.an_studiu, Materie.nume)
    )
    eligibile = [(p, nume) for p, nume in randuri if eligibilitate_pozitie(g, p)[0]]
    profesori = profesorii_materiilor(db, c, {p.id_materie for p, _ in eligibile})
    return [s.PozitiePublica(id=p.id_pozitie, materie=nume, specializare=p.specializare, an_studiu=p.an_studiu,
                             eligibil=True, motiv=None, profesori=profesori.get(p.id_materie, []))
            for p, nume in eligibile]


def eligibilitate_pozitie(g: Grupa | None, p: PozitieTutoriat) -> tuple[bool, str | None]:
    """Regula din `domain/tutoriate.py::eligibilitate`, pentru grupa aleasă."""
    if g is None:
        return False, "Alege-ți grupa."
    return eligibilitate(g.an_studiu, g.specializare, p.an_studiu, p.specializare, master=e_master(g.nume))


def _motiv_inchis(c: CampanieTutoriate | None, u: User | None) -> str | None:
    if c is None:
        return "Nu există o campanie de tutoriate în acest semestru."
    if accepta_aplicatii(c.stare) and not accepta_aplicatii(c.stare, c.termen_aplicare):
        return "Termenul-limită al aplicațiilor a trecut."
    if not accepta_aplicatii(c.stare):
        return "Recrutarea tutorilor nu e deschisă acum."
    if u is None:
        return "Conectează-te ca să aplici."
    return None


def _motiv_grupa(g: Grupa | None) -> str | None:
    if g is None:
        return "Alege-ți grupa."
    if e_master(g.nume):
        return "Studenții de la master nu pot ține tutoriate."
    if g.an_studiu == 1:
        return MOTIV_ANUL_1
    return None


def _motiv_fara_pozitii(g: Grupa) -> str:
    """De ce nu poate aplica din grupa aleasă, spus înainte de completarea formularului (#49)."""
    return "Nu e deschisă nicio materie la care să poți ține tutoriat (anii mai mici din domeniul tău)."


@router.get("/aplica", response_model=s.Formular)
def formularul(
    request: Request, id_grupa: int | None = Query(default=None), db: Session = Depends(get_db),
) -> s.Formular:
    """Formularul. `id_grupa` = grupa aleasă acum în formular (pozițiile eligibile și orele
    ocupate țin de ea); lipsă = grupa din aplicația trimisă, altfel cea din „Orarul meu”."""
    c = campania_curenta(db)
    sesiune = utilizator_curent(request)
    u = asigura_cont(db, sesiune) if sesiune and sesiune.get("sub") else None
    a = db.scalar(select(AplicatieTutoriat).where(
        AplicatieTutoriat.id_campanie == c.id_campanie, AplicatieTutoriat.id_user == u.id,
    )) if u and c else None
    g = (grupa_valida(db, c, id_grupa) if id_grupa else grupa_aplicantului(db, u, c, a)) if u and c else None
    motiv = _motiv_inchis(c, u)
    motiv_grupa = _motiv_grupa(g) if c and u else None
    g_ok = g if motiv_grupa is None else None  # grupa de la care se pot ține tutoriate
    pozitii = pozitii_publice(db, c, g_ok) if c and g_ok else []
    if g_ok and not pozitii:
        motiv_grupa, g_ok = _motiv_fara_pozitii(g_ok), None
    orar = orarul_aplicantului(db, c, u, g_ok) if c and g_ok and u else []
    return s.Formular(
        campanie=descrie_campanie(db, c) if c else None, deschis=motiv is None, motiv=motiv, motiv_grupa=motiv_grupa,
        grupa=g.nume if g else None, email_cont=u.email if u else None,
        grupe=grupe_de_ales(db, c) if c and u else [], id_grupa=g.id_grupa if g else None,
        certificat=descrie(certificatul(db, c.id_campanie, u.id)) if u and c else None,
        intreaba_engleza=bool(g_ok) and intreaba_engleza(g_ok.specializare, g_ok.an_studiu),
        ore_practica_maxime=ore_practica_maxime(g.specializare, g.an_studiu) if g else ORE_PRACTICA_MAX_GENERAL,
        intrebari=[descrie_intrebare(q) for q in intrebari_campaniei(db, c.id_campanie)] if c else [],
        pozitii=pozitii,
        zile=list(ZILE_GENERATOR), sloturi=list(ORE_DISPONIBILITATE),
        ocupate=ocupate_de_orar(db, c, u, g_ok, orar) if c and g_ok and u else [], orar=orar,
        aplicatie=descrie_aplicatia_mea(db, a) if a else None,
    )


def valideaza_raspunsuri(db: Session, c: CampanieTutoriate, primite: dict[str, str | list[str]]) -> dict[str, str | list[str]]:
    """Răspunsurile curate, doar pentru întrebările campaniei; 422 la o întrebare obligatorie
    fără răspuns sau la o opțiune inexistentă."""
    curate: dict[str, str | list[str]] = {}
    for q in intrebari_campaniei(db, c.id_campanie):
        v = primite.get(str(q.id_intrebare))
        optiuni = descrie_intrebare(q).optiuni
        if q.tip == "text":
            if v is not None and not isinstance(v, str):
                raise HTTPException(422, f"„{q.text}”: se așteaptă un text")
            v = (v or "").strip()[:4000]
            gol = not v
        elif q.tip == "single":
            if v not in (None, "") and (not isinstance(v, str) or v not in optiuni):
                raise HTTPException(422, f"„{q.text}”: alege una dintre opțiuni")
            gol = not v
        else:
            v = [v] if isinstance(v, str) else (v or [])
            if any(x not in optiuni for x in v):
                raise HTTPException(422, f"„{q.text}”: opțiune necunoscută")
            v = [o for o in optiuni if o in v]
            gol = not v
        if gol and q.obligatorie:
            raise HTTPException(422, f"„{q.text}” e obligatorie")
        if not gol:
            curate[str(q.id_intrebare)] = v
    return curate


@router.post("/aplica", response_model=s.AplicatieMea)
def aplica(body: s.AplicatieTrimisa, u: User = Depends(cont_conectat), db: Session = Depends(get_db)) -> s.AplicatieMea:
    c = campania_curenta(db)
    g = (grupa_valida(db, c, body.id_grupa) if body.id_grupa else grupa_in_campanie(db, u, c)) if c else None
    motiv = _motiv_inchis(c, u) or _motiv_grupa(g)
    if motiv:
        raise HTTPException(422, motiv if g is not None or c is None else "alege o grupă din anul campaniei")
    curate = valideaza_raspunsuri(db, c, body.raspunsuri)
    pozitii = {p.id_pozitie: p for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))}
    alese = {m.id_pozitie: m for m in body.materii}
    if not alese or any(i not in pozitii for i in alese):
        raise HTTPException(422, "alege cel puțin o materie dintre pozițiile deschise")
    verifica_engleza(db, c, u, g, body.preda_engleza)
    maxim = ore_practica_maxime(g.specializare, g.an_studiu)
    if body.ore_practica > maxim:
        raise HTTPException(422, f"orele de practică trebuie să fie între 0 și {maxim} la specializarea ta")
    sloturi = {(d.zi, d.slot): d.stare for d in body.disponibilitate}
    if any(slot not in ORE_DISPONIBILITATE for _, slot in sloturi):
        raise HTTPException(422, "disponibilitatea conține o oră în afara grilei (8–21)")

    acum = datetime.now()
    a = db.scalar(select(AplicatieTutoriat).where(AplicatieTutoriat.id_campanie == c.id_campanie, AplicatieTutoriat.id_user == u.id))
    if a is None:
        a = AplicatieTutoriat(id_campanie=c.id_campanie, id_user=u.id, creat_la=acum)
        db.add(a)
    a.raspunsuri, a.modificat_la, a.id_grupa = json.dumps(curate, ensure_ascii=False), acum, g.id_grupa
    a.telefon, a.email_contact = body.telefon, body.email_contact
    a.ore_practica, a.preda_engleza = body.ore_practica, body.preda_engleza
    a.prieteni = json.dumps(prietenii_curati(body.prieteni, u, a.email_contact or ""))
    db.flush()
    salveaza_materii(db, a, g, pozitii, alese)
    db.execute(delete(AplicatieDisponibilitate).where(AplicatieDisponibilitate.id_aplicatie == a.id_aplicatie))
    db.add_all(AplicatieDisponibilitate(id_aplicatie=a.id_aplicatie, zi=zi, slot=slot, stare=st) for (zi, slot), st in sloturi.items())
    db.commit()
    return descrie_aplicatia_mea(db, a)


def verifica_engleza(db: Session, c: CampanieTutoriate, u: User, g: Grupa, preda_engleza: bool) -> None:
    """„Sunt dispus să țin tutoriatul și în engleză” se întreabă doar la INFO, anii 2 și 3, iar
    „da” cere certificatul B2+ încărcat."""
    if preda_engleza and not intreaba_engleza(g.specializare, g.an_studiu):
        raise HTTPException(422, "doar studenții de la Informatică din anii 2 și 3 pot ține tutoriatul și în engleză")
    if preda_engleza and certificatul(db, c.id_campanie, u.id) is None:
        raise HTTPException(422, "pentru tutoriatele în engleză încarcă un certificat de limbă engleză, nivel cel puțin B2")


def salveaza_materii(
    db: Session, a: AplicatieTutoriat, g: Grupa, pozitii: dict[int, PozitieTutoriat], alese: dict[int, s.MaterieAleasa],
) -> None:
    """Materiile alese, păstrând deciziile responsabililor pe cele care rămân. Un student ține
    tutoriat doar la materiile eligibile; o materie neeligibilă o poate deschide doar un
    responsabil (eligibilitate forțată), altfel 422."""
    existente = {m.id_pozitie: m for m in db.scalars(select(AplicatieMaterie).where(AplicatieMaterie.id_aplicatie == a.id_aplicatie))}
    for id_p, m in existente.items():
        if id_p not in alese:
            db.delete(m)
    toate_eligibile, derogari = True, False
    for id_p, aleasa in alese.items():
        eligibil, motiv = eligibilitate_pozitie(g, pozitii[id_p])
        m = existente.get(id_p) or AplicatieMaterie(id_aplicatie=a.id_aplicatie, id_pozitie=id_p)
        m.eligibil, fortat = eligibil, bool(m.fortat)
        m.nota_obtinuta, m.tip_sala, m.profesor = round(aleasa.nota, 2), aleasa.tip_sala, aleasa.profesor
        if not (eligibil or fortat):
            materie = db.get(Materie, pozitii[id_p].id_materie)
            raise HTTPException(422, f"{materie.nume if materie else 'materia'}: {motiv}")
        if eligibil:
            m.stare_derogare, m.justificare = None, None
        derogari |= m.stare_derogare is not None
        toate_eligibile &= eligibil or fortat
        db.add(m)
    a.eligibil, a.derogare_ceruta = toate_eligibile, derogari
