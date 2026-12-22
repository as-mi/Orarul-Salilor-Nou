"""Panoul „Calendar ASMI”: evenimentele publice sau pentru anumite grupuri, opțional cu o sală
a facultății rezervată (rezervarea legată ține pasul cu evenimentul și dispare odată cu el)."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from csv import Error as csv_Error
from datetime import date, datetime, time, timedelta
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioada_efectiva
from ..db.models import BannerEveniment, Departament, Eveniment, EvenimentPublic, Grupa, RezervareSala, Sala, User
from ..db.vocabular import CATEGORII_EVENIMENT, ROLURI_CALENDAR, TIPURI_LOC
from ..domain.calendar import Public, vede
from ..domain.import_calendar import MODEL_CSV, EroareFisier, Rand, _simplu, citeste
from ..domain.import_voluntari import potrivire, variante
from ..public.calendar import (
    NIVELURI_AN,
    Grupe,
    bannere_pentru,
    eticheta_public,
    eveniment_json,
    evenimente_in,
    nivel_grupe,
    profil_cont,
    roluri_cont,
)
from .deps import utilizator_conectat
from ..voluntari import verifica_departamente
from .interfata import _citeste_imaginea
from .sali import PublicIn, conflicte, publicuri_valide

router = APIRouter(prefix="/calendar", tags=["admin: calendar ASMI"])

Admin = Annotated[dict[str, Any], Depends(utilizator_conectat)]

#: Câte sugestii arată completarea titlului și printre câte evenimente (cele mai recente) caută.
MAX_SUGESTII = 8
MAX_EVENIMENTE_SUGESTII = 5000


@router.get("/optiuni")
def optiuni(db: Session = Depends(get_db)) -> dict:
    """Ce se poate alege în formular: categoriile, anii de studiu și specializările existente,
    rolurile propuse, sălile, felurile de loc."""
    p = perioada_efectiva(db)
    ani: set[tuple[str, int]] = set()
    specializari: dict[str, str] = {}
    if p is not None:
        grupe = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ))}
        niveluri = nivel_grupe(grupe)
        ani = {(niveluri[g.id_grupa], g.an_studiu) for g in grupe.values() if g.tip == "grupa" and g.an_studiu}
        coduri = {g.specializare for g in grupe.values() if g.tip == "grupa" and g.specializare}
        nume = {g.specializare: g.nume for g in grupe.values() if g.tip == "specializare" and g.specializare}
        specializari = {c: nume.get(c, c) for c in sorted(coduri)}
    return {
        "tipuri_loc": TIPURI_LOC,
        "specializari": [{"valoare": c, "eticheta": n} for c, n in specializari.items()],
        "categorii": CATEGORII_EVENIMENT,
        "ani": [
            {"valoare": f"{n}:{a}", "eticheta": f"{NIVELURI_AN[n]} anul {a}"}
            for n, a in sorted(ani, key=lambda x: (x[0] != "licenta", x[1]))
        ],
        "roluri": [{"valoare": k, "eticheta": v} for k, v in ROLURI_CALENDAR.items()],
        "sali": [
            {"id": s.id_sala, "nume": s.nume}
            for s in db.scalars(select(Sala).where(Sala.tip == "fizica").order_by(Sala.nume))
        ],
    }


@router.get("")
def evenimente(de: date = Query(...), pana: date = Query(...), db: Session = Depends(get_db)) -> list[dict]:
    """Toate evenimentele din interval, și cele private (adminul le vede pe toate)."""
    return evenimente_in(db, datetime.combine(de, time.min), datetime.combine(pana, time.max))


def _fara_diacritice(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


@router.get("/sugestii")
def sugestii(q: str = Query("", max_length=160), db: Session = Depends(get_db)) -> list[dict]:
    """Completarea titlului, ca în Google Calendar: evenimentele de până acum al căror titlu se
    potrivește cu ce s-a scris (fără diacritice și majuscule), câte unul pe titlu — cel mai recent —,
    cu tot ce au (descriere, durată, loc, sală, cine le vede), ca formularul să le copieze.
    Întâi titlurile care încep cu textul, apoi cele care îl conțin într-un cuvânt, apoi restul."""
    cauta = _fara_diacritice(" ".join(q.split()))
    if len(cauta) < 2:
        return []
    alese: dict[str, tuple[int, Eveniment]] = {}
    for e in db.scalars(select(Eveniment).order_by(Eveniment.inceput.desc(), Eveniment.id.desc()).limit(MAX_EVENIMENTE_SUGESTII)):
        titlu = _fara_diacritice(" ".join(e.titlu.split()))
        if titlu in alese or cauta not in titlu:
            continue
        rang = 0 if titlu.startswith(cauta) else 1 if f" {cauta}" in f" {titlu}" else 2
        alese[titlu] = (rang, e)
    primele = sorted(alese.values(), key=lambda x: (x[0], -x[1].inceput.timestamp()))[:MAX_SUGESTII]
    ids = [e.id for _, e in primele] or [-1]
    publicuri: dict[int, list[EvenimentPublic]] = {}
    for x in db.scalars(select(EvenimentPublic).where(EvenimentPublic.id_eveniment.in_(ids)).order_by(EvenimentPublic.id)):
        publicuri.setdefault(x.id_eveniment, []).append(x)
    sali = {
        r.id_eveniment: (r, s)
        for r, s in db.execute(
            select(RezervareSala, Sala).join(Sala, Sala.id_sala == RezervareSala.id_sala).where(RezervareSala.id_eveniment.in_(ids))
        )
    }
    bannere = bannere_pentru(db, [e for _, e in primele])
    return [eveniment_json(e, publicuri.get(e.id, []), sali.get(e.id), bannere.get(e.id_banner)) for _, e in primele]


class PublicAles(BaseModel):
    public: bool = True
    publicuri: list[PublicIn] = []


@router.post("/acoperire")
def acoperire(body: PublicAles, db: Session = Depends(get_db)) -> dict:
    """Câte conturi din Orar ar vedea un eveniment cu aceste publicuri (după rolurile de la ultima
    lor conectare și grupa din „Orarul meu”). Un eveniment public îl vede oricine, și fără cont."""
    total = db.scalar(select(func.count()).select_from(User)) or 0
    if body.public:
        return {"conturi": total, "total": total, "fara_grupa": 0}
    publicuri = [Public(t, v) for t, v in publicuri_valide(False, body.publicuri, "un eveniment privat")]
    grupe = Grupe(db)
    conturi = fara_grupa = 0
    filtreaza_studenti = any(x.tip in ("an", "terminal", "spec") for x in publicuri)
    for u in db.scalars(select(User)):
        p = profil_cont(u, roluri_cont(u), grupe=grupe)
        if vede(False, publicuri, p):
            conturi += 1
        elif filtreaza_studenti and p.student and u.id_grupa is None:
            fara_grupa += 1
    return {"conturi": conturi, "total": total, "fara_grupa": fara_grupa}


def _link(v: str | None, ce: str) -> str | None:
    v = (v or "").strip()
    if not v:
        return None
    if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", v) and not v.lower().startswith(("http://", "https://")):
        raise HTTPException(422, f"{ce} trebuie să înceapă cu https://")
    if not v.lower().startswith(("http://", "https://")):
        v = "https://" + v
    u = urlparse(v)
    if not u.hostname or "." not in u.hostname or any(c.isspace() for c in v):
        raise HTTPException(422, f"{ce} nu e un link valid")
    return v


class EvenimentIn(BaseModel):
    titlu: str = Field(min_length=1, max_length=160)
    descriere: str | None = Field(default=None, max_length=4000)
    inceput: datetime
    sfarsit: datetime
    toata_ziua: bool = False
    #: „sala”, „online”, „extern” sau nimic; fără el: „sala” dacă vine o sală, „extern” dacă vine un loc
    tip_loc: str | None = None
    loc: str | None = Field(default=None, max_length=160)
    link_loc: str | None = Field(default=None, max_length=500)
    link: str | None = Field(default=None, max_length=500)
    categorie: str = "activitate"
    public: bool = True
    publicuri: list[PublicIn] = []
    #: Sală a facultății rezervată pe durata evenimentului (doar pentru evenimente de o zi).
    id_sala: int | None = None
    #: Doar ora de început (evenimentul „se termină când începe”); nu merge cu o sală rezervată.
    fara_sfarsit: bool = False
    #: Bannerul arătat în locul titlului (încărcat înainte cu POST /banner).
    id_banner: int | None = None
    #: #rrggbb; nimic = culoarea categoriei
    culoare: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    repeta_anual: bool = False
    forteaza: bool = False


def _normalizeaza(body: EvenimentIn) -> tuple[datetime, datetime, list[tuple[str, str]]]:
    if body.categorie not in CATEGORII_EVENIMENT:
        raise HTTPException(422, "categorie necunoscută")
    a, b = body.inceput.replace(second=0, microsecond=0, tzinfo=None), body.sfarsit.replace(second=0, microsecond=0, tzinfo=None)
    if body.toata_ziua:
        a, b = datetime.combine(a.date(), time.min), datetime.combine(b.date(), time(23, 59))
    elif body.fara_sfarsit:
        return a, a, publicuri_valide(body.public, body.publicuri, "un eveniment privat")
    if b < a or (not body.toata_ziua and b == a):
        raise HTTPException(422, "sfârșitul trebuie să fie după început")
    return a, b, publicuri_valide(body.public, body.publicuri, "un eveniment privat")


def _salveaza(db: Session, e: Eveniment, body: EvenimentIn, admin: dict[str, Any]) -> dict:
    a, b, publicuri = _normalizeaza(body)
    verifica_departamente(db, publicuri)
    tip_loc = body.tip_loc or ("sala" if body.id_sala is not None else "extern" if (body.loc or "").strip() else None)
    if tip_loc is not None and tip_loc not in TIPURI_LOC:
        raise HTTPException(422, "fel de loc necunoscut")
    if tip_loc == "sala" and body.id_sala is None:
        raise HTTPException(422, "alege sala")
    if tip_loc == "extern" and not (body.loc or "").strip():
        raise HTTPException(422, "scrie adresa sau numele locului")
    if tip_loc != "sala":
        body.id_sala = None
    if body.id_sala is not None and b == a and not body.toata_ziua:
        raise HTTPException(422, "pentru o sală rezervată pune și ora de final")
    if body.repeta_anual and body.id_sala is not None:
        raise HTTPException(422, "un eveniment anual nu poate rezerva o sală (rezervarea ar fi doar pentru primul an)")
    if body.id_banner is not None and db.get(BannerEveniment, body.id_banner) is None:
        raise HTTPException(404, "bannerul nu există; încarcă-l din nou")
    if body.id_sala is not None:
        if db.get(Sala, body.id_sala) is None:
            raise HTTPException(404, "sala nu există")
        if a.date() != b.date():
            raise HTTPException(422, "o sală se poate rezerva doar pentru un eveniment de o singură zi")
    e.titlu = " ".join(body.titlu.split())
    e.descriere = (body.descriere or "").strip() or None
    e.inceput, e.sfarsit, e.toata_ziua = a, b, body.toata_ziua
    e.tip_loc = tip_loc
    e.loc = None if tip_loc in (None, "sala") else ((body.loc or "").strip() or None)
    e.link_loc = None if tip_loc in (None, "sala") else _link(body.link_loc, "linkul locului")
    e.link = _link(body.link, "linkul cu detalii")
    e.categorie, e.public = body.categorie, body.public
    e.culoare = body.culoare.lower() if body.culoare else None
    e.repeta_anual = body.repeta_anual
    e.id_banner = body.id_banner
    if e.id is None:
        db.add(e)
    db.flush()

    db.execute(delete(EvenimentPublic).where(EvenimentPublic.id_eveniment == e.id))
    db.add_all(EvenimentPublic(id_eveniment=e.id, tip=t, valoare=v) for t, v in publicuri)

    rez = db.scalar(select(RezervareSala).where(RezervareSala.id_eveniment == e.id))
    if body.id_sala is None:
        if rez is not None:
            db.delete(rez)
    else:
        if rez is None:
            rez = RezervareSala(id_eveniment=e.id, creata_de=admin.get("nume") or "admin", creata_la=datetime.now())
            db.add(rez)
        rez.id_sala, rez.data, rez.repeta_pana = body.id_sala, a.date(), None
        rez.ora_inceput = a.time()
        rez.ora_sfarsit = b.time() if b.time() > a.time() else time(23, 59)
        rez.motiv = e.titlu[:160]
        db.flush()
        if not body.forteaza and (c := conflicte(db, rez, exclus=rez.id)):
            db.rollback()
            raise HTTPException(409, "Sala e deja ocupată: " + "; ".join(c[:3]))
    sterge_bannere_nefolosite(db)
    db.commit()
    return next(x for x in evenimente_in(db, a - timedelta(seconds=1), b) if x["id"] == e.id and "an_repetare" not in x)


@router.post("")
def creeaza(body: EvenimentIn, admin: Admin, db: Session = Depends(get_db)) -> dict:
    return _salveaza(db, Eveniment(creat_de=admin.get("nume") or "admin", creat_la=datetime.now()), body, admin)


@router.put("/{eid}")
def modifica(eid: int, body: EvenimentIn, admin: Admin, db: Session = Depends(get_db)) -> dict:
    e = db.get(Eveniment, eid)
    if e is None:
        raise HTTPException(404, "evenimentul nu există")
    return _salveaza(db, e, body, admin)


@router.delete("/{eid}")
def sterge(eid: int, db: Session = Depends(get_db)) -> dict:
    e = db.get(Eveniment, eid)
    if e is None:
        raise HTTPException(404, "evenimentul nu există")
    db.execute(delete(RezervareSala).where(RezervareSala.id_eveniment == eid))
    db.execute(delete(EvenimentPublic).where(EvenimentPublic.id_eveniment == eid))
    db.delete(e)
    db.flush()
    sterge_bannere_nefolosite(db)
    db.commit()
    return {"ok": True}


def sterge_bannere_nefolosite(db: Session, acum: datetime | None = None) -> int:
    """Șterge bannerele pe care nu le mai folosește niciun eveniment. Cele încărcate în ultima zi
    rămân: pot fi într-un formular încă nesalvat."""
    prag = (acum or datetime.now()) - timedelta(days=1)
    folosite = select(Eveniment.id_banner).where(Eveniment.id_banner.is_not(None))
    r = db.execute(delete(BannerEveniment).where(BannerEveniment.id.not_in(folosite), BannerEveniment.creat_la < prag))
    return r.rowcount or 0


#: Bannerele: PNG / JPEG / WebP / GIF, cel mult 3 MB și 4096 px pe latură.
FORMATE_BANNER = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp", "GIF": "image/gif"}
MARIME_MAX_BANNER = 3 * 1024 * 1024
LATURA_MAX_BANNER = 4096


@router.post("/banner", status_code=201)
async def incarca_banner(fisier: Annotated[UploadFile, File()], db: Session = Depends(get_db)) -> dict:
    """Încarcă un banner (aceeași imagine de două ori = același banner)."""
    continut = await fisier.read(MARIME_MAX_BANNER + 1)
    if len(continut) > MARIME_MAX_BANNER:
        raise HTTPException(413, f"imaginea e prea mare (cel mult {MARIME_MAX_BANNER // (1024 * 1024)} MB)")
    tip, w, h = _citeste_imaginea(continut, FORMATE_BANNER, LATURA_MAX_BANNER)
    amprenta = hashlib.sha256(continut).hexdigest()
    b = db.scalar(select(BannerEveniment).where(BannerEveniment.sha256 == amprenta))
    if b is None:
        b = BannerEveniment(tip_mime=tip, date=continut, marime=len(continut), latime=w, inaltime=h, sha256=amprenta)
        db.add(b)
    b.creat_la = datetime.now()  # proaspăt: nu-l șterge curățenia până nu se salvează formularul
    db.commit()
    return {"id": b.id, "url": f"/api/calendar/banner/{b.id}?v={amprenta[:12]}", "latime": b.latime, "inaltime": b.inaltime}


# ------------------------------------------------------------------ importul din CSV / ICS

MARIME_MAX_IMPORT = 1024 * 1024
MAX_EVENIMENTE_IMPORT = 500


@router.get("/import/model")
def model_import() -> Response:
    """Un CSV de completat (se deschide direct în Excel: BOM UTF-8, ca diacriticele să rămână)."""
    return Response(
        MODEL_CSV.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="model-calendar-asmi.csv"'},
    )


#: Cuvintele coloanei „public” (fără diacritice, litere mici) → publicul lor.
PUBLICURI_IMPORT: dict[str, tuple[str, str]] = {
    "conectati": ("conectati", ""), "toti cei conectati": ("conectati", ""),
    "studenti": ("studenti", ""),
    "terminal": ("terminal", ""), "an terminal": ("terminal", ""), "ani terminali": ("terminal", ""),
    "voluntari": ("rol", "voluntar"), "voluntar": ("rol", "voluntar"), "toti voluntarii": ("rol", "voluntar"),
    "cddd": ("rol", "cddd"),
}
TOTI = {"", "public", "toti", "toata lumea", "oricine"}


def public_din(text: str, deps: list[Departament]) -> tuple[bool, list[PublicIn]]:
    """Coloana „public” a importului: gol (sau „public”) = toată lumea; altfel grupuri despărțite
    prin „|”: `conectati`, `studenti`, `terminal` (studenții din anii terminali), `voluntari` (toți), `cddd`, `rol:<rol>` și
    `voluntari:<departamente>` (despărțite prin „;” sau „,”, după nume, cheie sau inițiale)."""
    if _simplu(text) in TOTI:
        return True, []
    dupa_text: dict[str, set[str]] = {}
    for d in deps:
        for v in variante(d.nume, d.cheie):
            dupa_text.setdefault(v, set()).add(d.cheie)

    def departament(nume: str) -> str:
        gasite = dupa_text.get(potrivire(nume), set())
        if len(gasite) != 1:
            raise ValueError(f"„{nume.strip()}” nu e un departament (" + ", ".join(d.nume for d in deps if d.activ) + ")")
        return next(iter(gasite))

    rez: list[PublicIn] = []
    for bucata in (b for b in re.split(r"\|", text) if b.strip()):
        fel, _, rest = bucata.partition(":")
        s = _simplu(fel)
        if rest.strip() and s in ("voluntari", "voluntar", "dep", "departament", "departamente"):
            rez += [PublicIn(tip="dep", valoare=departament(n)) for n in re.split(r"[;,/]", rest) if n.strip()]
        elif rest.strip() and s == "rol":
            rez.append(PublicIn(tip="rol", valoare=rest.strip()[:60]))
        elif s in PUBLICURI_IMPORT:
            tip, valoare = PUBLICURI_IMPORT[s]
            rez.append(PublicIn(tip=tip, valoare=valoare))  # type: ignore[arg-type]
        else:
            rez.append(PublicIn(tip="dep", valoare=departament(bucata)))
    return False, rez


def _eveniment_din(r: Rand, deps: list[Departament]) -> EvenimentIn:
    """Rândul citit → formularul obișnuit (fără sală): aceleași verificări ca la „Adaugă”."""
    loc, link_loc, tip_loc = r.loc, None, None
    if loc and re.match(r"https?://", loc, re.IGNORECASE):
        tip_loc, link_loc, loc = "online", loc, None
    elif loc:
        tip_loc = "extern"
    body = EvenimentIn(
        titlu=r.titlu, descriere=r.descriere, inceput=r.inceput, sfarsit=r.sfarsit, toata_ziua=r.toata_ziua,
        fara_sfarsit=r.fara_sfarsit, tip_loc=tip_loc, loc=loc, link_loc=link_loc, link=r.link, categorie=r.categorie,
        culoare=r.culoare, repeta_anual=r.repeta_anual,
    )
    try:
        body.public, body.publicuri = public_din(r.public, deps)
    except ValueError as e:
        raise HTTPException(422, f"public: {e}") from e
    _normalizeaza(body)
    _link(body.link, "linkul cu detalii")
    _link(body.link_loc, "linkul locului")
    return body


CAMPURI = {"titlu": "titlul", "descriere": "descrierea", "loc": "locul", "link": "linkul", "link_loc": "linkul locului"}


def _mesaj_validare(e: ValidationError) -> str:
    err = e.errors()[0]
    camp = CAMPURI.get(str(err["loc"][0]) if err["loc"] else "", "un câmp")
    if err["type"] == "string_too_long":
        return f"{camp} e prea lung (cel mult {err['ctx']['max_length']} de caractere)"
    return f"{camp}: {err['msg']}"


@router.post("/import")
async def importa(
    fisier: Annotated[UploadFile, File()],
    admin: Admin,
    aplica: Annotated[bool, Form()] = False,
    alese: Annotated[str, Form(max_length=20_000)] = "",
    db: Session = Depends(get_db),
) -> dict:
    """Citește un CSV sau ICS. Fără `aplica`: doar arată ce s-ar adăuga (și ce nu merge), cu cine
    vede fiecare eveniment (coloana „public”; ICS-urile sunt publice). Cu `aplica`: adaugă
    evenimentele bune (doar rândurile din `alese`, dacă e dat); cele care există deja (același
    titlu, aceeași oră de început) sunt sărite, așa că același fișier importat de două ori nu
    dublează nimic."""
    continut = await fisier.read(MARIME_MAX_IMPORT + 1)
    if len(continut) > MARIME_MAX_IMPORT:
        raise HTTPException(413, "fișierul e prea mare (cel mult 1 MB)")
    try:
        citit = citeste(fisier.filename or "", continut, CATEGORII_EVENIMENT)
    except EroareFisier as e:
        raise HTTPException(422, str(e)) from e
    except (csv_Error, ValueError) as e:
        raise HTTPException(422, f"fișierul nu se poate citi: {e}") from e
    if len(citit.randuri) > MAX_EVENIMENTE_IMPORT:
        raise HTTPException(422, f"prea multe evenimente ({len(citit.randuri)}; cel mult {MAX_EVENIMENTE_IMPORT} odată)")

    try:
        doar = {int(x) for x in alese.split(",") if x.strip()} if alese.strip() else None
    except ValueError as e:
        raise HTTPException(422, "alese: numerele rândurilor, despărțite prin virgulă") from e
    deps = list(db.scalars(select(Departament)))
    erori = [{"rand": n, "mesaj": m} for n, m in citit.erori]
    bune: list[tuple[Rand, EvenimentIn]] = []
    for r in citit.randuri:
        try:
            bune.append((r, _eveniment_din(r, deps)))
        except ValidationError as e:
            erori.append({"rand": r.rand, "mesaj": _mesaj_validare(e)})
        except HTTPException as e:
            erori.append({"rand": r.rand, "mesaj": str(e.detail)})
    erori.sort(key=lambda x: x["rand"])

    existente: set[tuple[str, datetime]] = set()
    if bune:
        de, pana = min(b.inceput for _, b in bune), max(b.inceput for _, b in bune)
        existente = {
            (" ".join(t.split()).casefold(), i)
            for t, i in db.execute(select(Eveniment.titlu, Eveniment.inceput).where(Eveniment.inceput.between(de - timedelta(days=1), pana + timedelta(days=1))))
        }
    evenimente, adaugate = [], 0
    for r, body in bune:
        a, _, _ = _normalizeaza(body)
        cheie = (" ".join(body.titlu.split()).casefold(), a)
        exista = cheie in existente
        existente.add(cheie)  # același eveniment de două ori în fișier: doar o dată
        if aplica and not exista and (doar is None or r.rand in doar):
            _salveaza(db, Eveniment(creat_de=admin.get("nume") or "admin", creat_la=datetime.now()), body, admin)
            adaugate += 1
        evenimente.append({
            "rand": r.rand, "titlu": body.titlu, "inceput": r.inceput.isoformat(timespec="minutes"),
            "sfarsit": r.sfarsit.isoformat(timespec="minutes"), "toata_ziua": r.toata_ziua, "fara_sfarsit": r.fara_sfarsit,
            "categorie": r.categorie, "loc": r.loc, "avertismente": r.avertismente, "exista": exista,
            "public": body.public, "culoare": body.culoare, "repeta_anual": body.repeta_anual,
            "publicuri": [{"tip": p.tip, "valoare": p.valoare, "eticheta": eticheta_public(p.tip, p.valoare)} for p in body.publicuri],
        })
    return {
        "evenimente": evenimente,
        "erori": erori,
        "noi": sum(not e["exista"] for e in evenimente),
        "existente": sum(e["exista"] for e in evenimente),
        "adaugate": adaugate,
    }
