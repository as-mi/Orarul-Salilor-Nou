"""„Orarul meu” personalizat, ținut pe cont: orele scoase și orele adăugate din alte grupe.

Pornește de la orarul grupei contului (`orar_grupa`, cu semigrupa contului) și îl
personalizează:

* **ore scoase** — orice oră, după cheia ei (`app/domain/personalizare.py`), în `USER.ASCUNSE`.
  Răspunsul le păstrează, marcate `ascunsa`, ca interfața să le poată repune;
* **tutoriate** — ascunse implicit, apar cele bifate (`USER.TUTORIATE_ALESE`), ca pe orarul
  public al grupei;
* **tutoriatele ținute** de cont (rânduri în TUTOR) — apar mereu, marcate `tinut`, chiar și
  fără grupă salvată (atunci orarul are doar tutoriatele);
* **ore adăugate** din alte grupe, serii sau ani (`ORA_ADAUGATA`) — legături, nu copii: fiecare
  se caută la fiecare cerere în orarul curent al grupei sursă, deci urmează orarul oficial.
  Cele care nu se mai găsesc apar în `lipsa`, cu eticheta de la adăugare.

Exportul în calendar al „Orarului meu” și abonamentul lui (`app/public/export.py`) folosesc
`orarul_meu` / `activitati_vizibile`, deci calendarul arată exact ce arată pagina.
"""
from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import calendar_academic, perioada_efectiva
from ..db.models import Grupa, OraAdaugata, Tutor, Tutoriat, User
from ..domain.personalizare import cheie, vizibile
from .eu import cont_curent
from .orar import _saptamana_curenta, _saptamana_info, _tutoriate, orar_grupa

router = APIRouter(prefix="/api/eu/orar", tags=["orarul meu"])

#: Câte ore din alte grupe poate adăuga un cont (un orar întreg are ~30).
MAX_ADAUGATE = 80
MAX_CHEI = 500

Cheie = Annotated[str, StringConstraints(max_length=300)]


def _lista(text: str | None) -> list[str]:
    try:
        v = json.loads(text) if text else []
    except ValueError:
        return []
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def _eticheta(a: dict, sursa: str) -> str:
    tip = f" {a['tip']}" if a.get("tip") else ""
    return f"{a['materie']}{tip} · {a['zi']} {a['inceput']}–{a['sfarsit']} · {sursa}"


def tutoriate_tinute(db: Session, u: User) -> list[dict]:
    """Tutoriatele semestrului afișat pe care le ține contul, ca activități (`tinut`)."""
    p = perioada_efectiva(db)
    if p is None:
        return []
    ids = select(Tutor.id_tutoriat).where(Tutor.id_user == u.id)
    curenta = _saptamana_curenta(calendar_academic(db), p, date.today())
    return [{**a, "tinut": True, "ascunsa": False} for a in _tutoriate(db, p, Tutoriat.id_tutoriat.in_(ids), curenta)]


def _doar_tutoriate(db: Session, u: User, tinute: list[dict]) -> dict:
    """„Orarul meu” al unui tutor fără grupă salvată: doar tutoriatele pe care le ține."""
    p = perioada_efectiva(db)
    curenta = _saptamana_curenta(calendar_academic(db), p, date.today())
    return {
        "perioada": {"an": p.an_univ, "semestru": p.semestru}, "titlu": "Orarul meu",
        "subtitlu": "Tutoriatele pe care le ții", "saptamana_curenta": _saptamana_info(curenta),
        "grupa": None, "activitati": tinute, "ascunse": [], "tutoriate_alese": sorted(set(_lista(u.tutoriate_alese))), "lipsa": [],
    }


def orarul_meu(db: Session, u: User) -> dict:
    """Orarul grupei contului, personalizat; `grupa: None` dacă contul n-are grupă aleasă (cu
    activități doar dacă ține tutoriate)."""
    g = db.get(Grupa, u.id_grupa) if u.id_grupa else None
    tinute = tutoriate_tinute(db, u)
    if g is None:
        return _doar_tutoriate(db, u, tinute) if tinute else {"grupa": None}
    orar = orar_grupa(g.slug, u.semigrupa, db)  # 404 dacă grupa nu e în anul curent
    ascunse = set(_lista(u.ascunse))
    id_tinute = {a["id"] for a in tinute}
    activitati = [{**a, "ascunsa": cheie(a) in ascunse, **({"tinut": True} if a["id"] in id_tinute else {})}
                  for a in orar["activitati"]]
    proprii = {a["id"] for a in activitati}
    activitati += [a for a in tinute if a["id"] not in proprii]
    proprii |= id_tinute

    adaugate = db.scalars(
        select(OraAdaugata).where(OraAdaugata.id_user == u.id).order_by(OraAdaugata.creat_la, OraAdaugata.id)
    )
    surse: dict[str, dict | None] = {}
    lipsa = []
    for r in adaugate:
        if r.sursa_slug not in surse:
            try:
                surse[r.sursa_slug] = orar_grupa(r.sursa_slug, None, db)
            except HTTPException:
                surse[r.sursa_slug] = None  # grupa nu mai există în anul curent
        sursa = surse[r.sursa_slug]
        gasita = next((a for a in sursa["activitati"] if cheie(a) == r.cheie), None) if sursa else None
        if gasita is None:
            lipsa.append({"id": r.id, "eticheta": r.eticheta, "slug": r.sursa_slug})
        elif gasita["id"] not in proprii:  # altfel ora e deja în orarul grupei (ex. un curs comun)
            proprii.add(gasita["id"])
            activitati.append({
                **gasita, "ascunsa": False,
                "adaugata": {"id": r.id, "sursa": sursa["titlu"], "slug": r.sursa_slug},
            })

    return {
        **orar,
        "grupa": {"slug": g.slug, "nume": g.nume},
        "activitati": activitati,
        "ascunse": sorted(ascunse),
        "tutoriate_alese": sorted(set(_lista(u.tutoriate_alese))),
        "lipsa": lipsa,
    }


def activitati_vizibile(orar: dict) -> list[dict]:
    """Ce apare în „Orarul meu” (și în calendarul lui): fără orele scoase, tutoriatele doar
    cele bifate; orele adăugate (se scot ștergându-le) și tutoriatele ținute apar mereu."""
    proprii = [a for a in orar["activitati"] if not a.get("adaugata") and not a.get("tinut")]
    mereu = [a for a in orar["activitati"] if a.get("adaugata") or a.get("tinut")]
    return vizibile(proprii, set(orar["ascunse"]), set(orar["tutoriate_alese"]), orice=True) + mereu


# ── rutele ─────────────────────────────────────────────────────────────────────────────


@router.get("")
def orarul_meu_personalizat(u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    return orarul_meu(db, u)


class Ascunse(BaseModel):
    ascunse: list[Cheie] = Field(default_factory=list, max_length=MAX_CHEI)
    tutoriate_alese: list[Cheie] = Field(default_factory=list, max_length=MAX_CHEI)


@router.put("/ascunse")
def salveaza_ascunse(body: Ascunse, u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    """Orele scoase și tutoriatele bifate, ca liste întregi (ultima alegere câștigă)."""
    u.ascunse = json.dumps(sorted(set(body.ascunse)), ensure_ascii=False)
    u.tutoriate_alese = json.dumps(sorted(set(body.tutoriate_alese)), ensure_ascii=False)
    db.commit()
    return orarul_meu(db, u)


class Abonare(BaseModel):
    cheie: Cheie = Field(min_length=1)
    ales: bool


@router.put("/tutoriate")
def aboneaza_tutoriat(body: Abonare, u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    """Bifează sau debifează un tutoriat (din pagina publică), fără să atingă restul alegerilor."""
    alese = set(_lista(u.tutoriate_alese))
    alese = alese | {body.cheie} if body.ales else alese - {body.cheie}
    if len(alese) > MAX_CHEI:
        raise HTTPException(422, "prea multe tutoriate alese")
    u.tutoriate_alese = json.dumps(sorted(alese), ensure_ascii=False)
    db.commit()
    return {"tutoriate_alese": sorted(alese)}


class Adaugare(BaseModel):
    slug: str = Field(min_length=1, max_length=200)
    cheie: str = Field(min_length=1, max_length=400)


@router.post("/adaugate")
def adauga_ora(body: Adaugare, u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    """Adaugă în „Orarul meu” o oră din orarul curent al altei grupe (o dată; repetat = nimic)."""
    sursa = orar_grupa(body.slug, None, db)  # 404 dacă grupa nu există în anul curent
    a = next((x for x in sursa["activitati"] if cheie(x) == body.cheie), None)
    if a is None:
        raise HTTPException(404, "ora nu mai există în orarul grupei")
    exista = db.scalar(select(OraAdaugata.id).where(
        OraAdaugata.id_user == u.id, OraAdaugata.sursa_slug == body.slug, OraAdaugata.cheie == body.cheie,
    ))
    if exista is None:
        numar = db.scalar(select(func.count()).select_from(OraAdaugata).where(OraAdaugata.id_user == u.id))
        if numar >= MAX_ADAUGATE:
            raise HTTPException(422, f"Poți adăuga cel mult {MAX_ADAUGATE} de ore din alte grupe.")
        db.add(OraAdaugata(id_user=u.id, sursa_slug=body.slug, cheie=body.cheie, eticheta=_eticheta(a, sursa["titlu"])))
        db.commit()
    return orarul_meu(db, u)


@router.delete("/adaugate/{id_ora}")
def sterge_ora(id_ora: int, u: User = Depends(cont_curent), db: Session = Depends(get_db)) -> dict:
    """Scoate o oră adăugată; doar dintre ale contului curent."""
    sters = db.execute(delete(OraAdaugata).where(OraAdaugata.id == id_ora, OraAdaugata.id_user == u.id))
    if not sters.rowcount:
        raise HTTPException(404, "ora adăugată nu există")
    db.commit()
    return orarul_meu(db, u)
