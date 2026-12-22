"""Orarul public: opțiunile de căutare, orarul unei grupe / săli / profesor, sălile libere
într-o fereastră și gradul de ocupare al sălilor. Totul pe perioada efectivă (implicită sau,
fără una, cea mai recentă cu ore)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select, union
from sqlalchemy.orm import Session, aliased

from ..db.engine import get_db
from ..db.interogari import calendar_academic, perioada_efectiva
from ..db.models import (
    Grupa, Materie, Ora, OraGrupa, OraProfesor, Perioada, Profesor, RezervareSala, Sala, Tutoriat,
)
from ..db.vocabular import ZILE
from ..domain.calendar import Public, rezervare_acopera, vede
from ..domain.saptamani import CalendarAcademic, Saptamana, se_tine
from ..tutoriate.exceptii_orar import anulat_in_saptamana, anunturi_noi, exceptie_in_saptamana, exceptii_tutoriate

router = APIRouter(prefix="/api/orar", tags=["orar public"])

#: Denumirile specializărilor (codurile vin din numele formațiunilor).
DOMENII = {
    "INFO": "Informatică",
    "CTI": "Calculatoare și Tehnologia Informației",
    "MATE": "Matematică",
    "MATE-INFO": "Matematică-Informatică",
    "MATE-APL": "Matematici Aplicate",
    "INFO-EN": "INFO-EN",
}
#: Pentru gradul de ocupare: o săptămână de lucru, luni-vineri, 8-20.
ORE_DISPONIBILE = 5 * 12


def _perioada(db: Session) -> Perioada:
    p = perioada_efectiva(db)
    if p is None:
        raise HTTPException(404, "niciun orar publicat încă")
    return p


def _hm(t: time) -> str:
    return t.strftime("%H:%M")


def _saptamana_info(s: Saptamana | None) -> dict | None:
    return None if s is None else {"numar": s.numar, "paritate": s.paritate.value, "exact": s.exact}


def _saptamana_curenta(cal: CalendarAcademic, p: Perioada, azi: date) -> Saptamana | None:
    """Săptămâna de azi, doar dacă azi cade chiar în semestrul afișat."""
    from ..domain.an_universitar import an_universitar_al

    if an_universitar_al(azi) != p.an_univ:
        return None
    per = cal.perioada(azi)
    if per is not None and per.semestru not in (None, p.semestru):
        return None
    return cal.saptamana(azi)


def _activitati(db: Session, p: Perioada, conditie, curenta: Saptamana | None) -> list[dict]:  # noqa: ANN001
    proprietar = aliased(Grupa)
    rows = db.execute(
        select(Ora, Materie, Profesor, Sala, proprietar)
        .join(proprietar, proprietar.id_grupa == Ora.id_grupa)
        .outerjoin(Materie, Materie.id_materie == Ora.id_materie)
        .outerjoin(Profesor, Profesor.id_profesor == Ora.id_profesor)
        .outerjoin(Sala, Sala.id_sala == Ora.id_sala)
        .where(Ora.id_perioada == p.id_perioada, conditie)
        .order_by(Ora.ora_inceput)
    ).all()
    # profesorii în plus („A / B”), în ordinea: titularul, apoi ceilalți
    altii: dict[int, list[tuple[Profesor, str | None]]] = {}
    for op, x in db.execute(
        select(OraProfesor, Profesor)
        .join(Profesor, Profesor.id_profesor == OraProfesor.id_profesor)
        .where(OraProfesor.id_ora.in_([o.id_ora for o, *_r in rows] or [-1]))
        .order_by(OraProfesor.saptamani, Profesor.nume)
    ).all():
        altii.setdefault(op.id_ora, []).append((x, op.saptamani))

    def profi(o: Ora, pr: Profesor | None) -> list[dict]:
        lista = [(pr, None)] if pr else []
        lista += altii.get(o.id_ora, [])
        return [{"nume": x.nume, "slug": x.slug, "saptamani": sapt} for x, sapt in lista]

    return [
        {
            "id": o.id_ora,
            "zi": o.zi_saptamana,
            "inceput": _hm(o.ora_inceput),
            "sfarsit": _hm(o.ora_sfarsit),
            "materie": m.nume if m else "",
            "denumire": m.denumire if m else None,
            "tip": o.tip_ora_materie,
            "profesor": " / ".join(x["nume"] for x in profi(o, pr)) or None,
            "profesor_slug": pr.slug if pr else None,
            "profesori": profi(o, pr),
            "sala": s.nume if s else None,
            "sala_slug": s.slug if s else None,
            "frecventa": o.frecventa,
            "saptamani": o.saptamani,
            "semigrupa": o.semigrupa,
            "sectiune": o.sectiune,
            "pentru": g.nume,
            "pentru_tip": g.tip,
            "se_tine": None if curenta is None else se_tine(o.frecventa, o.saptamani, curenta),
        }
        for o, m, pr, s, g in rows
    ]


def _eticheta_tutoriat(t: Tutoriat) -> str:
    serii = t.serii.split(",")
    return f"Tutoriat {t.specializare} " + (f"seria {serii[0]}" if len(serii) == 1 else f"seriile {', '.join(serii)}")


def _tutoriate(db: Session, p: Perioada, conditie, curenta: Saptamana | None) -> list[dict]:  # noqa: ANN001
    """Tutoriatele semestrului, în forma activităților din orar (`pentru_tip` = „tutoriat”).
    ID-ul e negativ: nu e o oră din ORA (sesizările se leagă doar de ore)."""
    rows = db.execute(
        select(Tutoriat, Sala)
        .outerjoin(Sala, Sala.id_sala == Tutoriat.id_sala)
        .where(Tutoriat.an_univ == p.an_univ, Tutoriat.semestru == p.semestru, conditie)
        .order_by(Tutoriat.ora_inceput)
    ).all()
    exceptii = exceptii_tutoriate(db, [t.id_tutoriat for t, _ in rows])
    cu_anunt = anunturi_noi(db, [t.id_tutoriat for t, _ in rows])
    luni = date.today() - timedelta(days=date.today().weekday())
    return [
        {
            "id": -t.id_tutoriat,
            "zi": t.zi_saptamana,
            "inceput": _hm(t.ora_inceput),
            "sfarsit": _hm(t.ora_sfarsit),
            "materie": t.materie,
            "denumire": None,
            "tip": "tutoriat",
            "profesor": None,
            "profesor_slug": None,
            "profesori": [],
            "sala": s.nume if s else None,
            "sala_slug": s.slug if s else None,
            "frecventa": None,
            "saptamani": None,
            "semigrupa": None,
            "sectiune": None,
            "pentru": _eticheta_tutoriat(t),
            "pentru_tip": "tutoriat",
            # se țin în fiecare săptămână didactică, afară de cele anulate (#36)
            "se_tine": None if curenta is None else not anulat_in_saptamana(exceptii.get(t.id_tutoriat, []), luni),
            "exceptii": exceptii.get(t.id_tutoriat, []),
            "anunt_nou": t.id_tutoriat in cu_anunt,
            "exceptie_saptamana": exceptie_in_saptamana(exceptii.get(t.id_tutoriat, []), luni),
        }
        for t, s in rows
    ]


def _raspuns(
    db: Session, p: Perioada, titlu: str, subtitlu: str, conditie, extra: dict | None = None,  # noqa: ANN001
    conditie_tutoriate=None,  # noqa: ANN001
) -> dict:
    cal = calendar_academic(db)
    curenta = _saptamana_curenta(cal, p, date.today())
    activitati = _activitati(db, p, conditie, curenta)
    if conditie_tutoriate is not None:
        activitati += _tutoriate(db, p, conditie_tutoriate, curenta)
        activitati.sort(key=lambda a: a["inceput"])
    return {
        "perioada": {"an": p.an_univ, "semestru": p.semestru},
        "titlu": titlu,
        "subtitlu": subtitlu,
        "saptamana_curenta": _saptamana_info(curenta),
        "activitati": activitati,
        **(extra or {}),
    }


def _conditie_tutoriate(noduri: list[Grupa]):  # noqa: ANN202
    """Tutoriatele specializării și anului grupei, pentru toate seriile acelui an: nu se țin
    doar pe serii, iar pe orar sunt ascunse până le alege studentul („Afișează: Tutoriate”).
    Anul e prima cifră a seriei (Seria 13 → anul 1), ca în seriile din titlul tutoriatului.
    Grupele fără serie (masterul) nu primesc tutoriate."""
    from sqlalchemy import false

    conditii = [
        (Tutoriat.specializare == s.specializare)
        & func.concat(",", Tutoriat.serii).contains(f",{numar[0]}", autoescape=True)
        for s in noduri
        if s.tip == "serie" and s.specializare and (numar := s.nume.rsplit(" ", 1)[-1]).isdigit()
    ]
    return or_(*conditii) if conditii else false()


@router.get("/optiuni")
def optiuni(db: Session = Depends(get_db)) -> dict:
    """Ce se poate alege în căutare: grupele (cu nivel, domeniu, an), sălile, profesorii."""
    p = perioada_efectiva(db)
    if p is None:
        return {"perioada": None, "domenii": DOMENII, "grupe": [], "sali": [], "profesori": []}
    noduri = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ))}
    semigrupe: dict[int, list[str]] = {}
    for g in noduri.values():
        if g.tip == "semigrupa" and g.parinte:
            semigrupe.setdefault(g.parinte, []).append(g.nume.rsplit(" ", 1)[-1])
    grupe = []
    for g in noduri.values():
        if g.tip != "grupa":
            continue
        parinte = noduri.get(g.parinte) if g.parinte else None
        master = parinte is not None and parinte.tip == "specializare"
        grupe.append({
            "slug": g.slug,
            "nume": g.nume,
            "nivel": "master" if master else "licenta",
            "domeniu": g.specializare,
            "an": g.an_studiu,
            "semigrupe": sorted(semigrupe.get(g.id_grupa, [])),
        })
    grupe.sort(key=lambda x: x["nume"])
    are_ore = select(Ora.id_sala).where(Ora.id_perioada == p.id_perioada)
    sali = db.scalars(select(Sala).where(Sala.id_sala.in_(are_ore)).order_by(Sala.nume))
    are_prof = union(
        select(Ora.id_profesor).where(Ora.id_perioada == p.id_perioada),
        select(OraProfesor.id_profesor).join(Ora, Ora.id_ora == OraProfesor.id_ora).where(Ora.id_perioada == p.id_perioada),
    )
    profesori = db.scalars(select(Profesor).where(Profesor.id_profesor.in_(are_prof)).order_by(Profesor.nume))
    return {
        "perioada": {"an": p.an_univ, "semestru": p.semestru},
        "domenii": DOMENII,
        "grupe": grupe,
        "sali": [{"slug": s.slug, "nume": s.nume, "tip": s.tip} for s in sali],
        "profesori": [{"slug": x.slug, "nume": x.nume} for x in profesori],
    }


@router.get("/grupa/{slug}")
def orar_grupa(slug: str, semigrupa: str | None = None, db: Session = Depends(get_db)) -> dict:
    """Ce vede o grupă: activitățile ei, ale strămoșilor (serie, specializare), ale semigrupelor
    ei, plus cele legate explicit (pachete) de oricare dintre aceste noduri. Nu și ale fraților."""
    return orar_grupa_in(db, _perioada(db), slug, semigrupa)


def orar_grupa_in(db: Session, p: Perioada, slug: str, semigrupa: str | None = None) -> dict:
    """`orar_grupa` pentru o perioadă dată (tutoriatele citesc orarul semestrului campaniei)."""
    noduri = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ))}
    g = next((x for x in noduri.values() if x.slug == slug), None)
    if g is None:
        raise HTTPException(404, "grupa nu există")
    vizibile = {g.id_grupa}
    c = g.parinte
    while c is not None and c in noduri:
        vizibile.add(c)
        c = noduri[c].parinte
    copii = [x.id_grupa for x in noduri.values() if x.parinte == g.id_grupa]
    vizibile.update(copii)
    legate = select(OraGrupa.id_ora).where(OraGrupa.id_grupa.in_(vizibile))
    conditie = or_(Ora.id_grupa.in_(vizibile), Ora.id_ora.in_(legate))
    if semigrupa:
        conditie = conditie & or_(Ora.semigrupa.is_(None), Ora.semigrupa == semigrupa)
    lant = []
    c = g.parinte
    while c is not None and c in noduri:
        lant.append(noduri[c].nume)
        c = noduri[c].parinte
    domeniu = DOMENII.get(g.specializare or "", g.specializare or "")
    sub = " · ".join([domeniu, *reversed(lant[:-1])] if lant else [domeniu])
    if g.an_studiu:
        sub += f" · anul {g.an_studiu}"
    semigr = sorted(noduri[i].nume.rsplit(" ", 1)[-1] for i in copii if noduri[i].tip == "semigrupa")
    return _raspuns(
        db, p, g.nume, sub, conditie, {"semigrupe": semigr, "semigrupa": semigrupa},
        conditie_tutoriate=_conditie_tutoriate([noduri[i] for i in vizibile]),
    )


@router.get("/sala/{slug}")
def orar_sala(slug: str, request: Request, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db)
    s = db.scalar(select(Sala).where(Sala.slug == slug))
    if s is None:
        raise HTTPException(404, "sala nu există")
    tip = {"fizica": "sală", "externa": "locație externă", "virtuala": "online"}[s.tip]
    sub = tip + (f" · {s.nr_locuri} locuri" if s.nr_locuri else "")
    return _raspuns(
        db, p, s.nume, sub, Ora.id_sala == s.id_sala, {"rezervari": _rezervari_sala(request, db, s)},
        conditie_tutoriate=Tutoriat.id_sala == s.id_sala,
    )


def _rezervari_sala(request: Request, db: Session, s: Sala) -> list[dict]:
    """Rezervările viitoare ale sălii arătate pe orarul ei, pe care le poate vedea cine se uită."""
    from .calendar import profil_curent, publicuri_vizibile, rezervari_afisate

    profil = profil_curent(request, db)
    azi = date.today()
    return [
        {
            "id": r.id, "data": r.data.isoformat(), "repeta_pana": r.repeta_pana.isoformat() if r.repeta_pana else None,
            "ora_inceput": _hm(r.ora_inceput), "ora_sfarsit": _hm(r.ora_sfarsit), "motiv": r.motiv,
            "public": r.public, "publicuri": publicuri_vizibile(publicuri),
        }
        for r, _, publicuri in rezervari_afisate(db, azi, date.max, "in_orar_sala", s.id_sala)
        if vede(r.public, [Public(x.tip, x.valoare) for x in publicuri], profil)
    ]


@router.get("/profesor/{slug}")
def orar_profesor(slug: str, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db)
    pr = db.scalar(select(Profesor).where(Profesor.slug == slug))
    if pr is None:
        raise HTTPException(404, "profesorul nu există")
    conditie = or_(
        Ora.id_profesor == pr.id_profesor,
        Ora.id_ora.in_(select(OraProfesor.id_ora).where(OraProfesor.id_profesor == pr.id_profesor)),
    )
    return _raspuns(db, p, pr.nume, pr.titlu or "profesor", conditie)


def _tutoriate_semestru(p: Perioada):  # noqa: ANN202
    return select(Tutoriat).where(Tutoriat.an_univ == p.an_univ, Tutoriat.semestru == p.semestru)


def _durata(o: Ora | Tutoriat) -> float:
    a = datetime.combine(date.min, o.ora_inceput)
    b = datetime.combine(date.min, o.ora_sfarsit)
    return (b - a).seconds / 3600


@router.get("/sali")
def sali(db: Session = Depends(get_db)) -> dict:
    """Sălile fizice cu gradul de ocupare: ore pe săptămână (SI/SP contează jumătate) din 60."""
    p = _perioada(db)
    ore: dict[int, float] = {}
    for o in db.scalars(select(Ora).where(Ora.id_perioada == p.id_perioada, Ora.id_sala.isnot(None))):
        ore[o.id_sala] = ore.get(o.id_sala, 0) + _durata(o) * (0.5 if o.frecventa else 1)
    for t in db.scalars(_tutoriate_semestru(p).where(Tutoriat.id_sala.isnot(None))):
        ore[t.id_sala] = ore.get(t.id_sala, 0) + _durata(t)
    rezultat = [
        {
            "slug": s.slug,
            "nume": s.nume,
            "nr_locuri": s.nr_locuri,
            "blocata": s.blocata,
            "ore": round(ore.get(s.id_sala, 0), 1),
            "ocupare": round(min(1.0, ore.get(s.id_sala, 0) / ORE_DISPONIBILE), 3),
        }
        for s in db.scalars(select(Sala).where(Sala.tip == "fizica"))
    ]
    rezultat.sort(key=lambda x: (-x["ocupare"], x["nume"]))
    return {"perioada": {"an": p.an_univ, "semestru": p.semestru}, "ore_disponibile": ORE_DISPONIBILE, "sali": rezultat}


def _ora(text: str, camp: str) -> time:
    try:
        return time.fromisoformat(text)
    except ValueError as e:
        raise HTTPException(422, f"{camp}: ora trebuie să fie de forma 18:00") from e


@router.get("/sali-libere")
def sali_libere(
    data: date = Query(...),
    de_la: str = Query(...),
    pana_la: str = Query(...),
    db: Session = Depends(get_db),
) -> dict:
    """Sălile fizice, neblocate, fără nicio activitate care se ține în fereastra dată."""
    a, b = _ora(de_la, "de la"), _ora(pana_la, "până la")
    if a >= b:
        raise HTTPException(422, "ora de început trebuie să fie înaintea celei de sfârșit")
    from ..domain.an_universitar import an_universitar_al

    zi = ZILE[data.weekday()]
    cal = calendar_academic(db)
    sapt = cal.saptamana(data)
    per = cal.perioada(data)
    efectiva = _perioada(db)
    # perioada orarului: semestrul zilei, dacă structura îl știe și are orar; altfel cea afișată
    p = efectiva
    if per is not None and per.semestru is not None:
        p = db.scalar(
            select(Perioada).where(Perioada.an_univ == an_universitar_al(data), Perioada.semestru == per.semestru)
        ) or efectiva
    nedidactica = cal.din_structura(data) and sapt is None
    ocupate: set[int] = set()
    if not nedidactica:
        for o in db.scalars(
            select(Ora).where(
                Ora.id_perioada == p.id_perioada,
                Ora.zi_saptamana == zi,
                Ora.id_sala.isnot(None),
                Ora.ora_inceput < b,
                Ora.ora_sfarsit > a,
            )
        ):
            if se_tine(o.frecventa, o.saptamani, sapt):
                ocupate.add(o.id_sala)
        for t in db.scalars(
            _tutoriate_semestru(p).where(
                Tutoriat.zi_saptamana == zi,
                Tutoriat.id_sala.isnot(None),
                Tutoriat.ora_inceput < b,
                Tutoriat.ora_sfarsit > a,
            )
        ):
            ocupate.add(t.id_sala)
    # rezervările din panoul de admin (și cele ale evenimentelor din calendar) contează și în vacanță
    for r in db.scalars(
        select(RezervareSala).where(
            RezervareSala.data <= data, or_(RezervareSala.data == data, RezervareSala.repeta_pana >= data)
        )
    ):
        if rezervare_acopera(r, data, a, b):
            ocupate.add(r.id_sala)
    libere = [
        {"slug": s.slug, "nume": s.nume, "nr_locuri": s.nr_locuri}
        for s in db.scalars(select(Sala).where(Sala.tip == "fizica", Sala.blocata.is_(False)).order_by(Sala.nume))
        if s.id_sala not in ocupate
    ]
    return {
        "perioada": {"an": p.an_univ, "semestru": p.semestru},
        "zi": zi,
        "data": data.isoformat(),
        "de_la": _hm(a),
        "pana_la": _hm(b),
        "saptamana": _saptamana_info(sapt),
        "nedidactica": nedidactica,
        "perioada_zilei": (per.nume or per.fel) if per is not None and per.fel != "didactica" else None,
        "libere": libere,
        "ocupate": len(ocupate),
    }


@router.get("/tutoriate")
def tutoriate(db: Session = Depends(get_db)) -> dict:
    """Tutoriatele semestrului afișat, pe specializări și serii."""
    p = perioada_efectiva(db)
    if p is None:
        return {"perioada": None, "domenii": DOMENII, "tutoriate": []}
    cal = calendar_academic(db)
    curenta = _saptamana_curenta(cal, p, date.today())
    lista = _tutoriate(db, p, Tutoriat.id_tutoriat.isnot(None), curenta)
    ordine = {z: i for i, z in enumerate(ZILE)}
    lista.sort(key=lambda a: (a["pentru"], ordine.get(a["zi"], 9), a["inceput"]))
    return {"perioada": {"an": p.an_univ, "semestru": p.semestru}, "domenii": DOMENII, "tutoriate": lista}
