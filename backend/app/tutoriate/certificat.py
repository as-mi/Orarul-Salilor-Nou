"""Certificatul de limbă engleză (nivel cel puțin B2) al unui aplicant: `/api/tutoriate/aplica/certificat`.

Îl cere răspunsul „da” la „sunt dispus să țin tutoriatul și în engleză” (INFO, anii 2–3, vezi
`domain/tutoriate.py::intreaba_engleza`). Se încarcă înainte de trimiterea aplicației, câte unul pe
cont și campanie; responsabilii îl descarcă din detaliul aplicației. Fișierul stă în baza de
date (ca bannerele calendarului), deci nu ajunge niciodată pe disc sau servit ca pagină."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import AplicatieTutoriat, CampanieTutoriate, CertificatTutor, User
from ..domain.tutoriate import accepta_aplicatii
from . import schema as s
from .deps import cont_conectat

router = APIRouter()

#: PDF, JPEG sau PNG, recunoscute după primii octeți (nu după extensie), cel mult 5 MB.
SEMNATURI = ((b"%PDF-", "application/pdf"), (b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))
MARIME_MAX = 5 * 1024 * 1024


def certificatul(db: Session, id_campanie: int, id_user: int) -> CertificatTutor | None:
    return db.scalar(select(CertificatTutor).where(
        CertificatTutor.id_campanie == id_campanie, CertificatTutor.id_user == id_user,
    ))


def descrie(c: CertificatTutor | None) -> s.Certificat | None:
    return s.Certificat(nume=c.nume, marime=c.marime, incarcat_la=c.incarcat_la) if c else None


def tip_fisier(continut: bytes) -> str:
    for semnatura, tip in SEMNATURI:
        if continut.startswith(semnatura):
            return tip
    raise HTTPException(415, "certificatul trebuie să fie PDF, JPEG sau PNG")


def descarca(c: CertificatTutor) -> Response:
    """Fișierul, ca atașament (niciodată afișat în pagină)."""
    nume = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in c.nume) or "certificat"
    return Response(c.date, media_type=c.tip_mime, headers={
        "Content-Disposition": f'attachment; filename="{nume}"', "X-Content-Type-Options": "nosniff",
    })


def _campania_deschisa(db: Session) -> CampanieTutoriate:
    from .aplicare import campania_curenta  # aplicare importă acest modul

    c = campania_curenta(db)
    if c is None or not accepta_aplicatii(c.stare, c.termen_aplicare):
        raise HTTPException(422, "Recrutarea tutorilor nu e deschisă acum.")
    return c


@router.post("/aplica/certificat", response_model=s.Certificat, status_code=201)
async def incarca(
    fisier: Annotated[UploadFile, File()], u: User = Depends(cont_conectat), db: Session = Depends(get_db),
) -> s.Certificat:
    c = _campania_deschisa(db)
    continut = await fisier.read(MARIME_MAX + 1)
    if len(continut) > MARIME_MAX:
        raise HTTPException(413, f"certificatul e prea mare (cel mult {MARIME_MAX // (1024 * 1024)} MB)")
    if not continut:
        raise HTTPException(422, "fișierul e gol")
    tip = tip_fisier(continut)
    cert = certificatul(db, c.id_campanie, u.id) or CertificatTutor(id_campanie=c.id_campanie, id_user=u.id)
    cert.nume = (fisier.filename or "certificat").strip()[-200:] or "certificat"
    cert.tip_mime, cert.marime, cert.date, cert.incarcat_la = tip, len(continut), continut, datetime.now()
    db.add(cert)
    db.commit()
    return descrie(cert)


@router.get("/aplica/certificat")
def al_meu(u: User = Depends(cont_conectat), db: Session = Depends(get_db)) -> Response:
    c = _campania_curenta_sau_404(db)
    cert = certificatul(db, c.id_campanie, u.id)
    if cert is None:
        raise HTTPException(404, "nu ai încărcat un certificat")
    return descarca(cert)


@router.delete("/aplica/certificat", status_code=204)
def sterge(u: User = Depends(cont_conectat), db: Session = Depends(get_db)) -> None:
    c = _campania_deschisa(db)
    cert = certificatul(db, c.id_campanie, u.id)
    a = db.scalar(select(AplicatieTutoriat).where(
        AplicatieTutoriat.id_campanie == c.id_campanie, AplicatieTutoriat.id_user == u.id,
    ))
    if a is not None and a.preda_engleza:
        raise HTTPException(422, "aplicația ta cere certificatul (predai în engleză): retrimite-o întâi fără engleză")
    if cert is not None:
        db.delete(cert)
        db.commit()


def _campania_curenta_sau_404(db: Session) -> CampanieTutoriate:
    from .aplicare import campania_curenta

    c = campania_curenta(db)
    if c is None:
        raise HTTPException(404, "nu există o campanie de tutoriate")
    return c
