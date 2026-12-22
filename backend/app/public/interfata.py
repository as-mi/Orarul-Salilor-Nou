"""Tema de azi (fundal și footer) și imaginile temelor: publice, oricine vede site-ul."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import FisierInterfata
from ..interfata import teme_pe_zi
from ..voluntari import departamente, descrie_departament

router = APIRouter(prefix="/api/interfata", tags=["interfață"])


@router.get("")
def tema_de_azi(response: Response, db: Session = Depends(get_db)) -> dict:
    # se schimbă rar, dar trebuie să se schimbe la miezul nopții: un cache scurt
    response.headers["Cache-Control"] = "public, max-age=300"
    return teme_pe_zi(db, date.today())


@router.get("/departamente")
def lista_departamente(response: Response, db: Session = Depends(get_db)) -> list[dict]:
    """Departamentele voluntarilor, cu numele și culoarea lor (și cele dezactivate)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    return [descrie_departament(d) for d in departamente(db)]


@router.get("/fisier/{fid}")
def fisier(fid: int, request: Request, db: Session = Depends(get_db)) -> Response:
    # întâi doar antetul (fără conținut): un browser care o are deja primește 304
    rand = db.execute(
        select(FisierInterfata.sha256, FisierInterfata.tip_mime).where(FisierInterfata.id == fid)
    ).first()
    if rand is None:
        raise HTTPException(404, "imaginea nu există")
    sha, tip = rand
    antete = {
        # URL-ul poartă amprenta conținutului (?v=...), deci nu se schimbă niciodată
        "Cache-Control": "public, max-age=31536000, immutable",
        "ETag": f'"{sha}"',
        # tipul e cel verificat la încărcare; browserul nu are voie să ghicească altul
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": f'inline; filename="tema-{fid}"',
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if request.headers.get("if-none-match") == antete["ETag"]:
        return Response(status_code=304, headers=antete)
    date_ = db.scalar(select(FisierInterfata.date).where(FisierInterfata.id == fid))
    return Response(date_, media_type=tip, headers=antete)
