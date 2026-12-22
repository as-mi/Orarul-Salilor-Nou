"""„Customizează interfața” (permisiunea `interfata`): temele pe perioade și imaginile lor."""
from __future__ import annotations

import hashlib
import io
import unicodedata
import warnings
from datetime import date, datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from PIL import Image
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import Departament, FisierInterfata, TemaInterfata
from ..db.vocabular import TEME_PREDEFINITE
from ..interfata import teme_pe_zi, url_fisier
from ..voluntari import CULOARE, cheie_noua, departamente, descrie_departament
from .deps import utilizator_conectat

router = APIRouter(prefix="/interfata", tags=["admin: interfață"])

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]

#: Imaginile temelor sunt decoruri: 2 MB ajung pentru un GIF pixel art.
MARIME_MAX = 2 * 1024 * 1024
#: Formatele acceptate, după conținut (Pillow), nu după nume sau tipul declarat.
FORMATE = {"PNG": "image/png", "GIF": "image/gif", "WEBP": "image/webp"}
#: Peste atât, un GIF poate bloca tabul vizitatorului (decodarea e în browser).
LATURA_MAX = 2048
CADRE_MAX = 300
#: Spațiul total al imaginilor din bază.
SPATIU_TOTAL = 50 * 1024 * 1024


def _descrie_tema(t: TemaInterfata) -> dict:
    return {
        "id": t.id,
        "nume": t.nume,
        "zona": t.zona,
        "activa": t.activa,
        "de_la": t.de_la.isoformat(),
        "pana_la": t.pana_la.isoformat(),
        "anual": t.anual,
        "sursa": t.sursa,
        "cheie_predefinita": t.cheie_predefinita,
        "id_fisier": t.id_fisier,
        "text": t.text,
        "link": t.link,
        "miscare": t.miscare,
        "directie": t.directie,
        "durata_s": t.durata_s,
        "inaltime_px": t.inaltime_px,
        "estompare": t.estompare,
        "creat_de": t.creat_de,
        "actualizat_la": t.actualizat_la.isoformat(timespec="minutes"),
    }


def _descrie_fisier(f: FisierInterfata) -> dict:
    return {
        "id": f.id,
        "nume": f.nume,
        "tip_mime": f.tip_mime,
        "marime": f.marime,
        "latime": f.latime,
        "inaltime": f.inaltime,
        "url": url_fisier(f),
    }


class TemaIn(BaseModel):
    nume: str = Field(max_length=80)
    zona: Literal["fundal", "footer"]
    activa: bool = True
    de_la: date
    pana_la: date
    anual: bool = True
    sursa: Literal["predefinit", "imagine"]
    cheie_predefinita: Literal[TEME_PREDEFINITE] | None = None  # type: ignore[valid-type]
    id_fisier: int | None = None
    text: str | None = Field(default=None, max_length=40)
    link: str | None = Field(default=None, max_length=300)
    miscare: Literal["model", "traverseaza", "balans", "static"]
    directie: Literal["stanga", "dreapta"] = "dreapta"
    durata_s: int = Field(default=20, ge=2, le=600)
    inaltime_px: int = Field(default=48, ge=16, le=240)
    estompare: int = Field(default=0, ge=0, le=80)

    @field_validator("nume")
    @classmethod
    def _nume(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("dă-i temei un nume")
        return v

    @field_validator("text")
    @classmethod
    def _text(cls, v: str | None) -> str | None:
        return (v or "").strip() or None

    @field_validator("link")
    @classmethod
    def _link(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if not v:
            return None
        if "://" not in v:
            v = "https://" + v
        u = urlsplit(v)
        # doar adrese web obișnuite: fără javascript:, fără spații sau caractere de control
        if u.scheme not in ("http", "https") or not u.hostname or "." not in u.hostname or any(c.isspace() or ord(c) < 32 for c in v):
            raise ValueError("linkul trebuie să fie o adresă web, de ex. https://cid.galantom.ro")
        return v

    @model_validator(mode="after")
    def _coerent(self) -> TemaIn:
        if self.sursa == "predefinit" and self.cheie_predefinita is None:
            raise ValueError("alege un desen")
        if self.sursa == "imagine" and self.id_fisier is None:
            raise ValueError("alege o imagine")
        if not self.anual and self.pana_la < self.de_la:
            raise ValueError("perioada se termină înainte să înceapă")
        if self.zona != "footer":
            self.link = None  # pe fundal nu are pe ce da click
        return self


def _aplica(db: Session, t: TemaInterfata, body: TemaIn, autor: str) -> None:
    if body.sursa == "imagine" and db.get(FisierInterfata, body.id_fisier) is None:
        raise HTTPException(422, "imaginea aleasă nu există")
    valori = body.model_dump()
    if body.sursa == "predefinit":
        valori["id_fisier"] = None
    else:
        valori["cheie_predefinita"] = None
    # doar oprirea / pornirea nu e o editare: nu schimbă cine câștigă la perioade egale
    editata = t.id is None or any(getattr(t, k) != v for k, v in valori.items() if k != "activa")
    for camp, val in valori.items():
        setattr(t, camp, val)
    t.creat_de = t.creat_de or autor
    if editata:
        t.actualizat_la = datetime.now()


@router.get("")
def lista(db: Session = Depends(get_db)) -> dict:
    teme = db.scalars(select(TemaInterfata).order_by(TemaInterfata.zona, TemaInterfata.de_la, TemaInterfata.id))
    fisiere = db.scalars(select(FisierInterfata).order_by(FisierInterfata.creat_la.desc()))
    return {
        "teme": [_descrie_tema(t) for t in teme],
        "fisiere": [_descrie_fisier(f) for f in fisiere],
        "predefinite": list(TEME_PREDEFINITE),
    }


@router.get("/calendar")
def pe_data(data: date = Query(...), db: Session = Depends(get_db)) -> dict:
    """Ce ar vedea un vizitator în ziua dată: aceeași rezolvare ca ruta publică."""
    return {"data": data.isoformat(), **teme_pe_zi(db, data)}


@router.post("", status_code=201)
def creeaza(body: TemaIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    t = TemaInterfata()
    _aplica(db, t, body, (sesiune.get("nume") or "admin")[:120])
    db.add(t)
    db.commit()
    return _descrie_tema(t)


#: Fundalurile anotimpurilor (desen, nume, început, sfârșit, înălțimea pătratului, durata):
#: perioade anuale care se ating cap la cap. Februarie se termină pe 29: anul e doar purtătorul datei.
ANOTIMPURI = (
    ("petale", "Primăvară: petale", date(2026, 3, 1), date(2026, 5, 31), 192, 28),
    ("licurici", "Vară: licurici", date(2026, 6, 1), date(2026, 8, 31), 192, 48),
    ("frunze", "Toamnă: frunze care cad", date(2026, 9, 1), date(2026, 11, 30), 192, 24),
    ("zapada", "Iarnă: ninsoare", date(2026, 12, 1), date(2028, 2, 29), 192, 16),
)


@router.post("/anotimpuri", status_code=201)
def adauga_anotimpurile(sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    """Adaugă fundalurile celor patru anotimpuri; sare peste desenele care au deja o temă pe fundal."""
    existente = set(db.scalars(select(TemaInterfata.cheie_predefinita).where(TemaInterfata.zona == "fundal")))
    autor = (sesiune.get("nume") or "admin")[:120]
    noi = []
    for cheie, nume, de_la, pana_la, inaltime, durata in ANOTIMPURI:
        if cheie in existente:
            continue
        t = TemaInterfata()
        body = TemaIn(
            nume=nume, zona="fundal", de_la=de_la, pana_la=pana_la, anual=True, sursa="predefinit",
            cheie_predefinita=cheie, miscare="model", directie="stanga", durata_s=durata, inaltime_px=inaltime,
        )
        _aplica(db, t, body, autor)
        db.add(t)
        noi.append(t)
    db.commit()
    return {"adaugate": [_descrie_tema(t) for t in noi]}


@router.put("/{tid}")
def modifica(tid: int, body: TemaIn, sesiune: Sesiune, db: Session = Depends(get_db)) -> dict:
    t = db.get(TemaInterfata, tid)
    if t is None:
        raise HTTPException(404, "tema nu există")
    _aplica(db, t, body, (sesiune.get("nume") or "admin")[:120])
    db.commit()
    return _descrie_tema(t)


@router.delete("/{tid}")
def sterge(tid: int, db: Session = Depends(get_db)) -> dict:
    t = db.get(TemaInterfata, tid)
    if t is None:
        raise HTTPException(404, "tema nu există")
    db.delete(t)
    db.commit()
    return {"ok": True}


def _citeste_imaginea(
    continut: bytes, formate: dict[str, str] = FORMATE, latura_max: int = LATURA_MAX
) -> tuple[str, int, int]:
    """Tipul și dimensiunile, din conținut. Orice nu e o imagine validă într-unul din `formate` e refuzat."""
    nume_formate = ", ".join(f.replace("WEBP", "WebP") for f in formate)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(continut)) as im:
                fmt, (w, h) = im.format, im.size
                # numără cadrele din antete, fără să le decodeze
                cadre = getattr(im, "n_frames", 1)
                im.verify()
    except Exception as e:  # noqa: BLE001 -- orice eroare de citire înseamnă „nu e o imagine bună”
        raise HTTPException(422, f"fișierul nu e o imagine ({nume_formate})") from e
    if fmt not in formate:
        raise HTTPException(422, f"doar imagini {nume_formate}")
    if not (0 < w <= latura_max and 0 < h <= latura_max):
        raise HTTPException(422, f"imaginea trebuie să aibă cel mult {latura_max}×{latura_max} pixeli")
    if cadre > CADRE_MAX:
        raise HTTPException(422, f"animația are prea multe cadre ({cadre}; cel mult {CADRE_MAX})")
    return formate[fmt], w, h


def _nume_curat(nume: str | None) -> str:
    """Numele afișat în panou: fără cale și fără caractere de control (un NUL oprește Postgres)."""
    nume = (nume or "").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    nume = "".join(c for c in nume if unicodedata.category(c)[0] != "C").strip()
    return nume[:160] or "imagine"


@router.post("/fisiere", status_code=201)
async def incarca(fisier: Annotated[UploadFile, File()], db: Session = Depends(get_db)) -> dict:
    continut = await fisier.read(MARIME_MAX + 1)
    if len(continut) > MARIME_MAX:
        raise HTTPException(413, f"imaginea e prea mare (cel mult {MARIME_MAX // (1024 * 1024)} MB)")
    tip, w, h = _citeste_imaginea(continut)
    amprenta = hashlib.sha256(continut).hexdigest()
    existent = db.scalar(select(FisierInterfata).where(FisierInterfata.sha256 == amprenta))
    if existent is not None:
        return _descrie_fisier(existent)
    folosit = db.scalar(select(func.coalesce(func.sum(FisierInterfata.marime), 0))) or 0
    if folosit + len(continut) > SPATIU_TOTAL:
        raise HTTPException(
            413, f"spațiul pentru imagini e plin ({SPATIU_TOTAL // (1024 * 1024)} MB); șterge imagini nefolosite"
        )
    f = FisierInterfata(
        nume=_nume_curat(fisier.filename), tip_mime=tip, date=continut, marime=len(continut), latime=w, inaltime=h,
        sha256=amprenta, creat_la=datetime.now(),
    )
    db.add(f)
    db.commit()
    return _descrie_fisier(f)


@router.delete("/fisiere/{fid}")
def sterge_fisier(fid: int, db: Session = Depends(get_db)) -> dict:
    f = db.get(FisierInterfata, fid)
    if f is None:
        raise HTTPException(404, "imaginea nu există")
    folosita = db.scalar(select(TemaInterfata.nume).where(TemaInterfata.id_fisier == fid).limit(1))
    if folosita is not None:
        raise HTTPException(409, f"imaginea e folosită de tema „{folosita}”")
    db.delete(f)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ departamentele voluntarilor


class DepartamentIn(BaseModel):
    nume: str = Field(max_length=60)
    culoare: str
    activ: bool = True

    @field_validator("nume")
    @classmethod
    def _nume(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("dă-i departamentului un nume")
        return v

    @field_validator("culoare")
    @classmethod
    def _culoare(cls, v: str) -> str:
        if not CULOARE.fullmatch(v.strip()):
            raise ValueError("culoarea trebuie să fie de forma #rrggbb")
        return v.strip().lower()


def _nume_liber(db: Session, nume: str, exceptie: int | None = None) -> None:
    alt = db.scalar(select(Departament.id).where(func.lower(Departament.nume) == nume.lower()))
    if alt is not None and alt != exceptie:
        raise HTTPException(409, f"există deja departamentul „{nume}”")


@router.get("/departamente")
def lista_departamente(db: Session = Depends(get_db)) -> list[dict]:
    return [descrie_departament(d) for d in departamente(db)]


@router.post("/departamente", status_code=201)
def creeaza_departament(body: DepartamentIn, db: Session = Depends(get_db)) -> dict:
    _nume_liber(db, body.nume)
    ultima = db.scalar(select(func.max(Departament.ordine))) or 0
    d = Departament(cheie=cheie_noua(db, body.nume), nume=body.nume, culoare=body.culoare, activ=body.activ, ordine=ultima + 1)
    db.add(d)
    db.commit()
    return descrie_departament(d)


class OrdineIn(BaseModel):
    ids: list[int]


# înaintea lui /departamente/{did}, ca „ordine” să nu fie luat drept id
@router.put("/departamente/ordine")
def ordoneaza_departamente(body: OrdineIn, db: Session = Depends(get_db)) -> list[dict]:
    toate = {d.id: d for d in departamente(db)}
    if sorted(body.ids) != sorted(toate):
        raise HTTPException(422, "lista nu cuprinde exact departamentele existente")
    for i, did in enumerate(body.ids):
        toate[did].ordine = i
    db.commit()
    return [descrie_departament(d) for d in departamente(db)]


@router.put("/departamente/{did}")
def modifica_departament(did: int, body: DepartamentIn, db: Session = Depends(get_db)) -> dict:
    d = db.get(Departament, did)
    if d is None:
        raise HTTPException(404, "departamentul nu există")
    _nume_liber(db, body.nume, exceptie=did)
    # cheia rămâne: e în CSV-uri și în publicul evenimentelor
    d.nume, d.culoare, d.activ = body.nume, body.culoare, body.activ
    db.commit()
    return descrie_departament(d)
