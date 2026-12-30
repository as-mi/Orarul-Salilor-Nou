"""Campania de tutoriate: crearea și tranzițiile de stare (#20)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..admin.deps import utilizator_conectat
from ..db.engine import get_db
from ..db.models import AplicatieTutoriat, CampanieTutoriate, PozitieTutoriat, Tutoriat
from ..domain.tutoriate import (
    ContextCampanie, TranzitieRefuzata, accepta_aplicatii, acum_utc, in_utc, tranzitie, tranzitii_posibile,
)
from . import schema as s

router = APIRouter()

Sesiune = Annotated[dict[str, Any], Depends(utilizator_conectat)]


def campania(db: Session, id_campanie: int) -> CampanieTutoriate:
    c = db.get(CampanieTutoriate, id_campanie)
    if c is None:
        raise HTTPException(404, "campania nu există")
    return c


def _numara(db: Session, model: Any, *conditii: Any) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*conditii)) or 0


def descrie_campanie(db: Session, c: CampanieTutoriate) -> s.Campanie:
    aplicatii = AplicatieTutoriat.id_campanie == c.id_campanie
    return s.Campanie(
        id=c.id_campanie, an_univ=c.an_univ, semestru=c.semestru, stare=c.stare,
        creat_de=c.creat_de, creat_la=c.creat_la,
        nr_pozitii=_numara(db, PozitieTutoriat, PozitieTutoriat.id_campanie == c.id_campanie),
        nr_aplicatii=_numara(db, AplicatieTutoriat, aplicatii),
        nr_aplicatii_noi=_numara(db, AplicatieTutoriat, aplicatii, AplicatieTutoriat.stare == "in_asteptare"),
        confirmare_publicare=_confirmare(c),
        termen_aplicare=c.termen_aplicare.replace(tzinfo=timezone.utc) if c.termen_aplicare else None,
        accepta_aplicatii=accepta_aplicatii(c.stare, c.termen_aplicare),
    )


def _confirmare(c: CampanieTutoriate) -> s.ConfirmarePublicare | None:
    if c.confirmare_publicare is None or c.confirmat_la is None:
        return None
    return s.ConfirmarePublicare(materii=json.loads(c.confirmare_publicare), de=c.confirmat_de or "?", la=c.confirmat_la)


def context(db: Session, c: CampanieTutoriate) -> ContextCampanie:
    alta = db.scalar(select(CampanieTutoriate.id_campanie).where(
        CampanieTutoriate.an_univ == c.an_univ, CampanieTutoriate.semestru == c.semestru,
        CampanieTutoriate.stare == "activ", CampanieTutoriate.id_campanie != c.id_campanie,
    ).limit(1))
    return ContextCampanie(
        stare=c.stare,
        nr_pozitii=_numara(db, PozitieTutoriat, PozitieTutoriat.id_campanie == c.id_campanie),
        planificare_publicata=_numara(db, Tutoriat, Tutoriat.id_campanie == c.id_campanie) > 0,
        alta_activa=alta is not None,
    )


def pozitii_fara_tutor(db: Session, id_campanie: int) -> list[PozitieTutoriat]:
    """Pozițiile fără niciun candidat: niciun aplicant acceptat care a ales materia și poate
    fi alocat pe ea (repartiția o face planificarea, dintre candidați)."""
    from .date import candidati  # date importă din acest modul

    cu_candidati = set(candidati(db, id_campanie)[0])
    return [p for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == id_campanie))
            if p.id_pozitie not in cu_candidati]


def _pasi(db: Session, c: CampanieTutoriate, ctx: ContextCampanie) -> list[s.Pas]:
    """Ce mai e de făcut până la starea următoare."""
    if c.stare == "draft":
        return [s.Pas(text="Adaugă cel puțin o poziție", facut=ctx.nr_pozitii > 0),
                s.Pas(text="Stabilește termenul-limită al aplicațiilor", facut=c.termen_aplicare is not None),
                s.Pas(text="Deschide recrutarea", facut=False)]
    if c.stare == "recrutare_deschisa":
        aplicatii = _numara(db, AplicatieTutoriat, AplicatieTutoriat.id_campanie == c.id_campanie)
        return [s.Pas(text="Strânge aplicații de la tutori", facut=aplicatii > 0),
                s.Pas(text="Închide recrutarea și treci la selecție", facut=False)]
    if c.stare == "selectie_si_planificare":
        return [s.Pas(text="Acceptă și alocă cel puțin un tutor pe fiecare poziție",
                      facut=not pozitii_fara_tutor(db, c.id_campanie)),
                s.Pas(text="Rulează planificarea și publică tutoriatele", facut=ctx.planificare_publicata)]
    if c.stare == "activ":
        return [s.Pas(text="Tutoriatele sunt publicate", facut=True),
                s.Pas(text="La finalul semestrului, încheie campania", facut=False)]
    return [s.Pas(text="Campania s-a încheiat", facut=True)]


def detaliu(db: Session, c: CampanieTutoriate) -> s.StareCampanieDetaliu:
    ctx = context(db, c)
    return s.StareCampanieDetaliu(
        campanie=descrie_campanie(db, c), tranzitii=tranzitii_posibile(ctx), pasi=_pasi(db, c, ctx),
    )


def schimba_starea_campaniei(db: Session, c: CampanieTutoriate, stare: str) -> None:
    """Aplică tranziția (fără commit) sau ridică 422 cu motivul."""
    try:
        c.stare = tranzitie(context(db, c), stare)
    except TranzitieRefuzata as e:
        raise HTTPException(422, str(e)) from e


@router.get("/campanii", response_model=s.Campanii)
def campaniile(db: Session = Depends(get_db)) -> s.Campanii:
    toate = db.scalars(select(CampanieTutoriate).order_by(
        CampanieTutoriate.an_univ.desc(), CampanieTutoriate.semestru.desc(), CampanieTutoriate.id_campanie.desc(),
    ))
    return s.Campanii(campanii=[descrie_campanie(db, c) for c in toate])


@router.post("/campanii", response_model=s.Campanie)
def campanie_noua(body: s.CampanieNoua, sesiune: Sesiune, db: Session = Depends(get_db)) -> s.Campanie:
    deschisa = db.scalar(select(CampanieTutoriate.id_campanie).where(
        CampanieTutoriate.an_univ == body.an_univ, CampanieTutoriate.semestru == body.semestru,
        CampanieTutoriate.stare != "sesiune_incheiata",
    ).limit(1))
    if deschisa is not None:
        raise HTTPException(409, "semestrul are deja o campanie neîncheiată")
    c = CampanieTutoriate(
        an_univ=body.an_univ, semestru=body.semestru, creat_la=datetime.now(),
        creat_de=(sesiune.get("nume") or sesiune.get("email") or "responsabil")[:120],
    )
    db.add(c)
    db.flush()
    from .formular import adauga_intrebari_implicite  # formular importă din acest modul

    adauga_intrebari_implicite(db, c.id_campanie)
    db.commit()
    return descrie_campanie(db, c)


@router.get("/campanie/{id_campanie}", response_model=s.StareCampanieDetaliu)
def campania_detaliu(id_campanie: int, db: Session = Depends(get_db)) -> s.StareCampanieDetaliu:
    return detaliu(db, campania(db, id_campanie))


@router.post("/campanie/{id_campanie}/stare", response_model=s.StareCampanieDetaliu)
def schimba_starea(id_campanie: int, body: s.Tranzitie, db: Session = Depends(get_db)) -> s.StareCampanieDetaliu:
    c = campania(db, id_campanie)
    schimba_starea_campaniei(db, c, body.stare)
    db.commit()
    return detaliu(db, c)


@router.put("/campanie/{id_campanie}/termen", response_model=s.StareCampanieDetaliu)
def stabileste_termenul(id_campanie: int, body: s.TermenAplicare, db: Session = Depends(get_db)) -> s.StareCampanieDetaliu:
    """Termenul-limită al aplicațiilor (#45): se stabilește la ciornă și se poate muta cât
    recrutarea e deschisă; după el formularul se închide singur."""
    c = campania(db, id_campanie)
    if c.stare not in ("draft", "recrutare_deschisa"):
        raise HTTPException(422, "termenul se stabilește doar la ciornă sau cât recrutarea e deschisă")
    termen = in_utc(body.termen) if body.termen else None
    if termen is not None and termen <= acum_utc():
        raise HTTPException(422, "termenul-limită trebuie să fie în viitor")
    c.termen_aplicare = termen
    db.commit()
    return detaliu(db, c)


def materii_de_gestionat(db: Session, c: CampanieTutoriate) -> int | None:
    """Câte materii au studenți care nu pot ajunge la niciun tutoriat în ultima planificare
    (de gestionat manual); None = nicio planificare încă."""
    from .rulari import de_gestionat_din_ultima  # rulari importă din acest modul

    return de_gestionat_din_ultima(db, c)


def rezumat_overview(db: Session) -> dict[str, Any]:
    """Cardul „Tutoriate” din Overview: campania curentă (cea mai recentă neîncheiată, altfel
    ultima), aplicațiile noi și materiile de gestionat manual."""
    ordine = (CampanieTutoriate.an_univ.desc(), CampanieTutoriate.semestru.desc(), CampanieTutoriate.id_campanie.desc())
    c = db.scalar(select(CampanieTutoriate).where(CampanieTutoriate.stare != "sesiune_incheiata").order_by(*ordine).limit(1))
    c = c or db.scalar(select(CampanieTutoriate).order_by(*ordine).limit(1))
    if c is None:
        return {"campanie": None, "aplicatii_noi": 0, "de_gestionat": None}
    d = descrie_campanie(db, c)
    return {
        "campanie": {"id": c.id_campanie, "an": c.an_univ, "semestru": c.semestru, "stare": c.stare,
                     "pozitii": d.nr_pozitii, "aplicatii": d.nr_aplicatii},
        "aplicatii_noi": d.nr_aplicatii_noi,
        "de_gestionat": materii_de_gestionat(db, c),
    }
