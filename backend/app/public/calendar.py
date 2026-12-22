"""Calendarul ASMI public: grila unei luni (cu săptămânile academice) și evenimentele pe care
le poate vedea cine se uită. Evenimentele private se arată doar publicurilor lor: anul de
studiu și „an terminal” vin din grupa salvată în „Orarul meu”, restul din rolurile Keycloak."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import utilizator_curent
from ..db.engine import get_db
from ..db.interogari import calendar_academic
from ..db.models import BannerEveniment, Eveniment, EvenimentPublic, Grupa, RezervarePublic, RezervareSala, Sala, StructuraAn, User
from ..db.vocabular import FELURI_PERIOADA, ROLURI_CALENDAR
from ..domain.calendar import Profil, Public, rezervare_in_ziua, vede
from ..voluntari import chei_departamente

router = APIRouter(prefix="/api/calendar", tags=["calendar ASMI"])

NIVELURI_AN = {"licenta": "Licență", "master": "Master"}


def nivel_grupe(grupe: dict[int, Grupa]) -> dict[int, str]:
    """„master” pentru grupele agățate direct de o specializare, „licenta” în rest (ca în optiuni)."""
    return {
        gid: "master" if g.parinte in grupe and grupe[g.parinte].tip == "specializare" else "licenta"
        for gid, g in grupe.items()
    }


class Grupe:
    """Grupele unui an universitar, citite o singură dată (pentru profilul mai multor conturi)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self._ani: dict[str, tuple[dict[int, Grupa], dict[int, str]]] = {}

    def an(self, an_universitar: str) -> tuple[dict[int, Grupa], dict[int, str]]:
        if an_universitar not in self._ani:
            grupe = {x.id_grupa: x for x in self.db.scalars(select(Grupa).where(Grupa.an_universitar == an_universitar))}
            self._ani[an_universitar] = (grupe, nivel_grupe(grupe))
        return self._ani[an_universitar]


def profil_cont(
    u: User | None, roluri: frozenset[str], *, admin: bool = False, grupe: Grupe, g: Grupa | None = None
) -> Profil:
    """Profilul unui cont conectat: rolurile de realm, plus anul, specializarea și „an terminal”
    din grupa salvată în „Orarul meu”. Student = are grupă sau rolul `student` și nu e profesor."""
    if g is None and u is not None and u.id_grupa:
        g = grupe.db.get(Grupa, u.id_grupa)
    profesor = u is not None and u.rol == "profesor"
    baza: dict[str, Any] = {
        "logat": True, "admin": admin, "roluri": roluri,
        "departamente": chei_departamente(grupe.db, u) if u is not None else frozenset(),
        "student": not profesor and (g is not None or "student" in roluri),
    }
    if g is None or g.an_studiu is None:
        return Profil(**baza, specializare=g.specializare if g else None)
    toate, niveluri = grupe.an(g.an_universitar)
    nivel = niveluri.get(g.id_grupa, "licenta")
    ultimul = max(
        (x.an_studiu for x in toate.values()
         if x.tip == "grupa" and x.an_studiu and x.specializare == g.specializare and niveluri[x.id_grupa] == nivel),
        default=g.an_studiu,
    )
    return Profil(
        **baza, nivel=nivel, an_studiu=g.an_studiu, terminal=g.an_studiu >= ultimul, specializare=g.specializare
    )


def roluri_cont(u: User) -> frozenset[str]:
    """Rolurile de realm salvate pe cont la ultima conectare."""
    try:
        return frozenset(json.loads(u.roluri_sso or "{}").get("realm") or [])
    except (ValueError, AttributeError):
        return frozenset()


def profil_curent(request: Request, db: Session) -> Profil:
    s = utilizator_curent(request)
    if not s:
        return Profil()
    u = db.scalar(select(User).where(User.sso_sub == str(s.get("sub") or "")))
    return profil_cont(u, frozenset(s.get("roluri_realm") or []), admin=bool(s.get("e_admin")), grupe=Grupe(db))


def eticheta_public(tip: str, valoare: str) -> str:
    if tip == "conectati":
        return "Toți cei conectați"
    if tip == "studenti":
        return "Studenți"
    if tip == "terminal":
        return "An terminal"
    if tip == "spec":
        return valoare
    if tip == "an":
        nivel, _, an = valoare.partition(":")
        return f"{NIVELURI_AN.get(nivel, nivel)} anul {an}"
    if tip == "dep":
        return f"Departamentul {valoare}"  # frontendul arată numele și culoarea din lista departamentelor
    return ROLURI_CALENDAR.get(valoare, valoare)


def mutat_cu_ani(d: datetime, ani: int) -> datetime | None:
    """Aceeași zi și oră peste `ani` ani; None pentru 29 februarie într-un an nebisect."""
    try:
        return d.replace(year=d.year + ani)
    except ValueError:
        return None


def aparitii_anuale(evs: list[Eveniment], de: datetime, pana: datetime) -> list[tuple[Eveniment, int]]:
    """Aparițiile din interval ale evenimentelor care se repetă anual, fără cea originală:
    (eveniment, câți ani după original)."""
    rez = []
    for e in evs:
        for an in range(max(e.inceput.year + 1, de.year - 1), pana.year + 1):
            a, b = mutat_cu_ani(e.inceput, an - e.inceput.year), mutat_cu_ani(e.sfarsit, an - e.inceput.year)
            if a is not None and b is not None and a <= pana and b >= de:
                rez.append((e, an - e.inceput.year))
    return rez


def evenimente_in(db: Session, de: datetime, pana: datetime) -> list[dict[str, Any]]:
    """Toate evenimentele care ating intervalul, cu publicurile și sala rezervată (dacă au).
    Cele anuale apar și în anii de după, cu același id și `an_repetare` (anul aparitiei)."""
    evs = list(db.scalars(
        select(Eveniment).where(Eveniment.inceput <= pana, Eveniment.sfarsit >= de).order_by(Eveniment.inceput, Eveniment.id)
    ))
    anuale = aparitii_anuale(
        list(db.scalars(select(Eveniment).where(Eveniment.repeta_anual.is_(True), Eveniment.inceput <= pana))), de, pana
    )
    ids = [e.id for e in evs + [e for e, _ in anuale]] or [-1]
    publicuri: dict[int, list[EvenimentPublic]] = {}
    for x in db.scalars(select(EvenimentPublic).where(EvenimentPublic.id_eveniment.in_(ids)).order_by(EvenimentPublic.id)):
        publicuri.setdefault(x.id_eveniment, []).append(x)
    sali = {
        r.id_eveniment: (r, s)
        for r, s in db.execute(
            select(RezervareSala, Sala).join(Sala, Sala.id_sala == RezervareSala.id_sala).where(RezervareSala.id_eveniment.in_(ids))
        )
    }
    bannere = bannere_pentru(db, evs + [e for e, _ in anuale])
    rez = [eveniment_json(e, publicuri.get(e.id, []), sali.get(e.id), bannere.get(e.id_banner)) for e in evs]
    for e, ani in anuale:
        x = eveniment_json(e, publicuri.get(e.id, []), None, bannere.get(e.id_banner))
        a, b = mutat_cu_ani(e.inceput, ani), mutat_cu_ani(e.sfarsit, ani)
        assert a is not None and b is not None
        x |= {"inceput": a.isoformat(timespec="minutes"), "sfarsit": b.isoformat(timespec="minutes"), "an_repetare": a.year}
        rez.append(x)
    return sorted(rez, key=lambda x: (x["inceput"], x["id"]))


def bannere_pentru(db: Session, evs: list[Eveniment]) -> dict[int, dict[str, Any]]:
    """Bannerele evenimentelor: id -> {url, latime, inaltime} (URL-ul poartă amprenta: cache pe veci)."""
    ids = {e.id_banner for e in evs if e.id_banner is not None}
    if not ids:
        return {}
    return {
        b.id: {"id": b.id, "url": f"/api/calendar/banner/{b.id}?v={b.sha256[:12]}", "latime": b.latime, "inaltime": b.inaltime}
        for b in db.scalars(select(BannerEveniment).where(BannerEveniment.id.in_(ids)))
    }


def eveniment_json(
    e: Eveniment, publicuri: list[EvenimentPublic], rez: tuple[RezervareSala, Sala] | None, banner: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "id": e.id, "titlu": e.titlu, "descriere": e.descriere,
        "inceput": e.inceput.isoformat(timespec="minutes"), "sfarsit": e.sfarsit.isoformat(timespec="minutes"),
        "toata_ziua": e.toata_ziua, "loc": e.loc, "categorie": e.categorie, "public": e.public, "rezervare": None,
        "tip_loc": "sala" if rez else e.tip_loc, "link_loc": e.link_loc, "link": e.link,
        "sala": {"id": rez[1].id_sala, "nume": rez[1].nume, "slug": rez[1].slug} if rez else None,
        "publicuri": [{"tip": x.tip, "valoare": x.valoare, "eticheta": eticheta_public(x.tip, x.valoare)} for x in publicuri],
        "banner": banner,
        "culoare": e.culoare, "repeta_anual": e.repeta_anual,
        #: unde e evenimentul de fapt (aparițiile anuale au alte date în inceput / sfarsit)
        "inceput_original": e.inceput.isoformat(timespec="minutes"), "sfarsit_original": e.sfarsit.isoformat(timespec="minutes"),
        # fără oră de final: un eveniment cu oră care se termină când începe
        "fara_sfarsit": not e.toata_ziua and e.sfarsit == e.inceput,
    }


def rezervari_afisate(
    db: Session, start: date, sfarsit: date, unde: str, id_sala: int | None = None
) -> list[tuple[RezervareSala, Sala, list[RezervarePublic]]]:
    """Rezervările din panoul de admin (nu cele ale evenimentelor) care se arată `unde`
    („in_calendar” / „in_orar_sala”) și se țin cel puțin o dată între start și sfarsit."""
    q = (
        select(RezervareSala, Sala)
        .join(Sala, Sala.id_sala == RezervareSala.id_sala)
        .where(
            RezervareSala.id_eveniment.is_(None), getattr(RezervareSala, unde).is_(True), RezervareSala.data <= sfarsit,
            or_(RezervareSala.data >= start, RezervareSala.repeta_pana >= start),
        )
        .order_by(RezervareSala.data, RezervareSala.ora_inceput)
    )
    if id_sala is not None:
        q = q.where(RezervareSala.id_sala == id_sala)
    rows = db.execute(q).all()
    publicuri: dict[int, list[RezervarePublic]] = {}
    for x in db.scalars(select(RezervarePublic).where(RezervarePublic.id_rezervare.in_([r.id for r, _ in rows] or [-1]))):
        publicuri.setdefault(x.id_rezervare, []).append(x)
    return [(r, s, publicuri.get(r.id, [])) for r, s in rows]


def publicuri_vizibile(publicuri: list[Any]) -> list[dict[str, str]]:
    return [{"tip": x.tip, "valoare": x.valoare, "eticheta": eticheta_public(x.tip, x.valoare)} for x in publicuri]


def rezervari_ca_evenimente(db: Session, start: date, sfarsit: date) -> list[dict[str, Any]]:
    """Fiecare apariție a unei rezervări arătate în calendar, ca un „eveniment” de o zi."""
    rez = []
    for r, s, publicuri in rezervari_afisate(db, start, sfarsit, "in_calendar"):
        zi = max(start, r.data)
        while zi <= min(sfarsit, r.repeta_pana or r.data):
            if rezervare_in_ziua(r, zi):
                rez.append({
                    "id": f"r{r.id}-{zi.isoformat()}", "rezervare": r.id,
                    "titlu": r.motiv or f"Sala {s.nume} rezervată", "descriere": None,
                    "inceput": datetime.combine(zi, r.ora_inceput).isoformat(timespec="minutes"),
                    "sfarsit": datetime.combine(zi, r.ora_sfarsit).isoformat(timespec="minutes"),
                    "toata_ziua": False, "loc": None, "categorie": "rezervare", "public": r.public,
                    "tip_loc": "sala", "link_loc": None, "link": None, "banner": None, "fara_sfarsit": False,
                    "sala": {"id": s.id_sala, "nume": s.nume, "slug": s.slug},
                    "publicuri": publicuri_vizibile(publicuri),
                })
            zi += timedelta(days=1)
    return rez


#: Ce intră din „Structura anului universitar” în Calendarul ASMI (activitatea didactică și
#: licența nu: prima ar acoperi tot anul, a doua are termenele ei în calendar).
FELURI_DIN_STRUCTURA = ("vacanta", "sesiune", "restante", "liber")
PENTRU_TITLU = {"terminali": "anii terminali", "neterminali": "anii neterminali"}


def structura_ca_evenimente(db: Session, start: date, sfarsit: date) -> list[dict[str, Any]]:
    """Vacanțele, sesiunile (și restanțele) și zilele libere din structura anului, ca evenimente
    publice pe toată ziua. Nu se copiază: se citesc de fiecare dată, deci rămân la zi."""
    rez = []
    for p in db.scalars(
        select(StructuraAn)
        .where(StructuraAn.fel.in_(FELURI_DIN_STRUCTURA), StructuraAn.data_inceput <= sfarsit, StructuraAn.data_sfarsit >= start)
        .order_by(StructuraAn.data_inceput)
    ):
        titlu = p.nume or FELURI_PERIOADA[p.fel]
        if p.pentru in PENTRU_TITLU:
            titlu += f" ({PENTRU_TITLU[p.pentru]})"
        rez.append({
            "id": f"s{p.id}", "rezervare": None, "structura": p.id,
            "titlu": titlu, "descriere": f"{FELURI_PERIOADA[p.fel]}, din structura anului universitar {p.an_univ}.",
            "inceput": datetime.combine(p.data_inceput, time.min).isoformat(timespec="minutes"),
            "sfarsit": datetime.combine(p.data_sfarsit, time(23, 59)).isoformat(timespec="minutes"),
            "toata_ziua": True, "loc": None, "categorie": "academic", "public": True,
            "tip_loc": None, "link_loc": None, "link": None, "banner": None, "fara_sfarsit": False,
            "sala": None, "publicuri": [],
        })
    return rez


def grila_luna(luna: str) -> tuple[date, date, date]:
    """(prima zi a lunii, lunea de început a grilei, duminica de sfârșit)."""
    if not re.fullmatch(r"\d{4}-\d{2}", luna):
        raise HTTPException(422, "luna trebuie să fie de forma 2026-11")
    try:
        prima = date(int(luna[:4]), int(luna[5:]), 1)
    except ValueError as e:
        raise HTTPException(422, "lună inexistentă") from e
    urmatoarea = date(prima.year + prima.month // 12, prima.month % 12 + 1, 1)
    ultima = urmatoarea - timedelta(days=1)
    return prima, prima - timedelta(days=prima.weekday()), ultima + timedelta(days=6 - ultima.weekday())


def saptamani_grila(db: Session, start: date, sfarsit: date) -> list[dict[str, Any]]:
    """Un rând pe săptămâna calendaristică, cu numărul academic al primei zile care îl are."""
    cal = calendar_academic(db)
    rez = []
    luni = start
    while luni <= sfarsit:
        s = next((x for k in range(7) if (x := cal.saptamana(luni + timedelta(days=k))) is not None), None)
        rez.append({
            "luni": luni.isoformat(),
            "numar": s.numar if s else None,
            "paritate": s.paritate.value if s else None,
        })
        luni += timedelta(days=7)
    return rez


@router.get("")
def calendar_luna(request: Request, luna: str = Query(..., max_length=7), db: Session = Depends(get_db)) -> dict:
    prima, start, sfarsit = grila_luna(luna)
    profil = profil_curent(request, db)
    toate = evenimente_in(db, datetime.combine(start, time.min), datetime.combine(sfarsit, time.max))
    toate += rezervari_ca_evenimente(db, start, sfarsit) + structura_ca_evenimente(db, start, sfarsit)
    toate = sorted(toate, key=lambda e: e["inceput"])
    vizibile = [
        e for e in toate
        if vede(e["public"], [Public(p["tip"], p["valoare"]) for p in e["publicuri"]], profil)
    ]
    return {
        "luna": prima.strftime("%Y-%m"),
        "start": start.isoformat(),
        "sfarsit": sfarsit.isoformat(),
        "saptamani": saptamani_grila(db, start, sfarsit),
        "evenimente": vizibile,
        "admin": profil.admin,
        #: student conectat fără grupă în „Orarul meu”: nu vede evenimentele pe ani / specializări
        "fara_grupa": profil.student and profil.an_studiu is None and not profil.admin,
    }


@router.get("/banner/{bid}")
def banner(bid: int, request: Request, db: Session = Depends(get_db)) -> Response:
    """Bannerul unui eveniment. Ca imaginile temelor: tipul verificat la încărcare, fără ghicit,
    cache pe veci (URL-ul poartă amprenta) și 304 dacă browserul îl are deja."""
    rand = db.execute(select(BannerEveniment.sha256, BannerEveniment.tip_mime).where(BannerEveniment.id == bid)).first()
    if rand is None:
        raise HTTPException(404, "bannerul nu există")
    sha, tip = rand
    antete = {
        "Cache-Control": "public, max-age=31536000, immutable",
        "ETag": f'"{sha}"',
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": f'inline; filename="banner-{bid}"',
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if request.headers.get("if-none-match") == antete["ETag"]:
        return Response(status_code=304, headers=antete)
    return Response(db.scalar(select(BannerEveniment.date).where(BannerEveniment.id == bid)), media_type=tip, headers=antete)
