"""Serviciul `cititor`: execută citirile orarului cerute de admin, una câte una.

    python -m app.citire_web.worker

Ia din CITIRE_WEB rândurile în așteptare (SELECT … FOR UPDATE SKIP LOCKED), capturează orarul
grupelor și pe al profesorilor din Drive, le citește cu OCR, verifică grupele cu profesorii și
scrie rândurile în CITIRE_RAND. Nu se uită niciodată singur pe site-ul FMI: fără o citire cerută
din panoul de admin nu face nimic.
"""
from __future__ import annotations

import logging
import os
import shutil
import time
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlalchemy import select, update

from ..db.engine import sesiune
from ..db.models import CitireRand, CitireWeb
from .linkuri import rezolva_link
from .titluri import curata_titlu

log = logging.getLogger("cititor")
#: Unde stau capturile, câte un director per citire (`<id>/grupe`, `<id>/profesori`).
DIRECTOR = Path(os.environ.get("ORAR_CAPTURI", "data/capturi"))


def _acum() -> datetime:
    return datetime.now().replace(microsecond=0)


def director_citire(id_citire: int) -> Path:
    return DIRECTOR / str(id_citire)


def ia_citire() -> int | None:
    with sesiune() as db:
        c = db.scalar(
            select(CitireWeb)
            .where(CitireWeb.stare == "asteapta")
            .order_by(CitireWeb.id_citire)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if c is None:
            return None
        c.stare, c.progres = "ruleaza", "pornesc"
        db.commit()
        return c.id_citire


def _scrie(id_citire: int, **valori: object) -> None:
    with sesiune() as db:
        db.execute(update(CitireWeb).where(CitireWeb.id_citire == id_citire).values(**valori))
        db.commit()


def randuri_din_pagina(pagina, fisier: str) -> list[CitireRand]:  # noqa: ANN001
    """Rândurile unei pagini citite (`ocr.PaginaCitita`), cu titlul reparat ca formațiune."""
    formatiune = curata_titlu(pagina.titlu)
    return [
        CitireRand(
            formatiune=formatiune[:200],
            zi=a.zi,
            ore=a.ore,
            profesor=a.profesor[:200],
            materie=a.materie[:200],
            tip=a.tip[:24],
            frecventa=a.frecventa[:12],
            saptamani=a.saptamani[:80],
            semigrupa=a.semigrupa[:12],
            sala=a.sala[:80],
            incredere=float(a.incredere),
            nesigure=",".join(a.nesigure)[:120],
            bbox=",".join(str(v) for v in a.bbox),
            pagina=fisier[:80],
            confirmat=False,
            omis=False,
        )
        for a in pagina.activitati
    ]


def citeste(c: CitireWeb, progres: Callable[[str], None]) -> tuple[list[CitireRand], list[str]]:
    """Captura și citirea propriu-zisă. Întoarce rândurile (încă neadăugate) și raportul."""
    from .captura import OptiuniCaptura, captureaza_orar
    from .lexicon import Lexicon
    from .ocr import RapidOCR, citeste_fisier
    from .profesori import aplica_pe_randuri, citeste_orarul_profesorilor
    from .segmentare import EroareSegmentare

    radacina = director_citire(c.id_citire)
    shutil.rmtree(radacina, ignore_errors=True)
    raport: list[str] = []

    progres("capturez orarul grupelor din Drive (câteva minute)")
    grupe = captureaza_orar(rezolva_link(c.url_grupe), OptiuniCaptura(director=radacina / "grupe"))
    raport += grupe.avertismente
    progres("capturez orarul profesorilor din Drive (câteva minute)")
    profesori = captureaza_orar(rezolva_link(c.url_profesori), OptiuniCaptura(director=radacina / "profesori"))
    raport += profesori.avertismente

    with sesiune() as db:
        lexicon = Lexicon.din_baza(db)
    motor = RapidOCR()

    randuri: list[CitireRand] = []
    for i, pagina in enumerate(grupe.pagini, 1):
        if i == 1 or i % 5 == 0:
            progres(f"citesc orarul grupelor: pagina {i} din {len(grupe.pagini)}")
        try:
            citita = citeste_fisier(pagina.cale, motor, lexicon)
        except EroareSegmentare:
            continue  # copertă, tabelul sălilor
        if not citita.titlu.strip():
            raport.append(f"{pagina.cale.name}: pagină fără titlu, sărită")
            continue
        randuri += randuri_din_pagina(citita, str(pagina.cale.relative_to(radacina)))
    if not randuri:
        raise RuntimeError("orarul grupelor nu are nicio pagină citibilă")

    progres("citesc orarul profesorilor și îl compar cu cel al grupelor")
    index = citeste_orarul_profesorilor([p.cale for p in profesori.pagini], motor, lexicon)
    if not index.nume:
        raise RuntimeError("orarul profesorilor nu are nicio pagină citibilă")
    raport += aplica_pe_randuri(randuri, index).ca_text()
    raport += index.avertismente
    return randuri, raport


def executa(id_citire: int) -> None:
    with sesiune() as db:
        c = db.get(CitireWeb, id_citire)
        assert c is not None
        db.expunge(c)
    try:
        randuri, raport = citeste(c, lambda etapa: _scrie(id_citire, progres=etapa[:200]))
        with sesiune() as db:
            for r in randuri:
                r.id_citire = id_citire
            db.add_all(randuri)
            db.execute(
                update(CitireWeb)
                .where(CitireWeb.id_citire == id_citire)
                .values(
                    stare="gata", progres=f"{len(randuri)} activități citite",
                    raport="\n".join(raport), terminat_la=_acum(),
                )
            )
            db.commit()
    except Exception as e:  # noqa: BLE001  # orice eșec ajunge la admin, nu oprește serviciul
        log.error("citirea %s a eșuat:\n%s", id_citire, traceback.format_exc())
        _scrie(id_citire, stare="esuat", eroare=str(e)[:2000] or type(e).__name__, terminat_la=_acum())


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    # o citire rămasă „ruleaza” e una întreruptă de o oprire a serviciului: nu se mai termină
    while True:
        try:
            with sesiune() as db:
                db.execute(
                    update(CitireWeb)
                    .where(CitireWeb.stare == "ruleaza")
                    .values(
                        stare="esuat", eroare="serviciul cititor a fost oprit în timpul citirii", terminat_la=_acum()
                    )
                )
                db.commit()
            break
        except Exception:  # noqa: BLE001  # baza încă pornește / migrările încă rulează
            time.sleep(3)
    log.info("cititorul așteaptă citiri cerute din panoul de admin")
    while True:
        try:
            id_citire = ia_citire()
        except Exception:  # noqa: BLE001
            log.exception("nu pot citi coada")
            time.sleep(5)
            continue
        if id_citire is None:
            time.sleep(3)
            continue
        log.info("citirea %s pornește", id_citire)
        executa(id_citire)


if __name__ == "__main__":
    main()
