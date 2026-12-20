"""Serviciul `cititor`: execută citirile orarului cerute de admin, una câte una.

    python -m app.citire_web.worker

Ia din CITIRE_WEB rândurile în așteptare (SELECT … FOR UPDATE SKIP LOCKED), capturează orarul
grupelor și pe al profesorilor din Drive, le citește cu OCR, verifică grupele cu profesorii și
scrie rândurile în CITIRE_RAND. Nu se uită niciodată singur pe site-ul FMI: fără o citire cerută
din panoul de admin nu face nimic.
"""
from __future__ import annotations

import json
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
        c.stare, c.progres, c.inceput_la = "ruleaza", "pornesc", _acum()
        db.commit()
        return c.id_citire


def _scrie(id_citire: int, **valori: object) -> None:
    with sesiune() as db:
        db.execute(update(CitireWeb).where(CitireWeb.id_citire == id_citire).values(**valori))
        db.commit()


#: Etapele unei citiri, în ordine (CITIRE_WEB.ETAPA e indexul de la 1).
ETAPE = (
    "capturez orarul grupelor din Drive",
    "capturez orarul profesorilor din Drive",
    "citesc orarul grupelor (OCR)",
    "citesc orarul profesorilor și îl compar cu al grupelor",
    "capturez și citesc orarul tutoriatelor",
)
#: Etapa tutoriatelor e doar pentru citirile care au și linkul lor.
ETAPA_TUTORIATE = 5
#: Printre primele pagini ale orarului grupelor e tabelul oficial al sălilor (pagina 2).
PAGINI_INTRODUCERE = 5


def etape_citire(cu_tutoriate: bool) -> tuple[str, ...]:
    return ETAPE if cu_tutoriate else ETAPE[: ETAPA_TUTORIATE - 1]
#: Câte linii păstrează jurnalul (cele mai noi).
LINII_JURNAL = 400


class Jurnal:
    """Ce face citirea acum: etapa, cât din ea e gata și un jurnal cu ora fiecărui pas.

    Fiecare mesaj ajunge imediat în CITIRE_WEB, ca adminul să vadă citirea înaintând.
    """

    def __init__(self, scrie: Callable[..., None], etape: tuple[str, ...] = ETAPE) -> None:
        self._scrie = scrie
        self.etape = etape
        self.linii: list[str] = []
        self.etapa: int | None = None
        self.pas: int | None = None
        self.total: int | None = None

    def incepe(self, etapa: int) -> None:
        self.etapa, self.pas, self.total = etapa, None, None
        self(f"etapa {etapa} din {len(self.etape)}: {self.etape[etapa - 1]}")

    def __call__(self, mesaj: str, pas: int | None = None, total: int | None = None) -> None:
        if total is not None:
            self.pas, self.total = pas, total
        mesaj = " ".join(mesaj.split())  # o eroare pe mai multe rânduri rămâne o singură linie
        self.linii = [*self.linii, f"{datetime.now():%H:%M:%S} {mesaj}"][-LINII_JURNAL:]
        log.info("%s", mesaj)
        self._scrie(
            progres=mesaj[:200], etapa=self.etapa, pas=self.pas, total=self.total, jurnal="\n".join(self.linii)
        )


def uniformizeaza_materiile(randuri: list[CitireRand]) -> int:
    """Aceeași materie, scrisă la fel în toată citirea (vezi `consens`). Întoarce câte grafii
    au fost înlocuite."""
    from .consens import repara_romane, variante_canonice

    for r in randuri:
        r.materie = repara_romane(r.materie)
    schimbari = variante_canonice(r.materie for r in randuri)
    for r in randuri:
        r.materie = schimbari.get(r.materie, r.materie)
    return len(schimbari)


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
            sectiune=a.sectiune[:16],
            incredere=float(a.incredere),
            nesigure=",".join(a.nesigure)[:120],
            bbox=",".join(str(v) for v in a.bbox),
            pagina=fisier[:80],
            confirmat=False,
            omis=False,
        )
        for a in pagina.activitati
    ]


def _tabelul_salilor(cale: Path, motor, progres: Jurnal, i: int, n: int) -> list:  # noqa: ANN001
    """Tabelul oficial al sălilor (Sală PBT / Laborator PBT / Nr. locuri), dacă e pe pagină."""
    from .capacitati import citeste_capacitati
    from .sali import sala_dupa_forma

    try:
        gasite = citeste_capacitati(cale, motor)
    except Exception as e:  # noqa: BLE001  # o pagină de introducere ciudată nu oprește citirea
        progres(f"pagina {i} din {n}: n-am putut citi tabelul de pe ea ({e})", i, n)
        return []
    # un tabel de săli are mai multe rânduri care chiar arată a săli (nu antetul orarului)
    # Un tabel de săli are mai multe rânduri care chiar arată a săli (nu antetul orarului). Din el
    # păstrăm doar rândurile cu formă de sală: o notă sau o celulă zgomotoasă nu devine o sală nouă.
    sali = [c for c in gasite if sala_dupa_forma(c.nume)]
    return sali if len(sali) >= 5 else []


def citeste(c: CitireWeb, progres: Jurnal) -> tuple[list[CitireRand], list[str], list]:
    """Captura și citirea propriu-zisă. Întoarce rândurile (încă neadăugate), raportul și
    tabelul sălilor găsit în orar (`[(nume, locuri)]`, gol dacă nu e)."""
    from .captura import OptiuniCaptura, captureaza_orar
    from .lexicon import Lexicon, imbina
    from .ocr import RapidOCR, citeste_fisier
    from .profesori import aplica_pe_randuri, citeste_orarul_profesorilor
    from .segmentare import EroareSegmentare

    radacina = director_citire(c.id_citire)
    shutil.rmtree(radacina, ignore_errors=True)
    raport: list[str] = []

    progres.incepe(1)
    url = rezolva_link(c.url_grupe)
    if url != c.url_grupe:
        progres(f"linkul grupelor duce la {url}")
    grupe = captureaza_orar(url, OptiuniCaptura(director=radacina / "grupe"), progres)
    raport += grupe.avertismente
    progres(f"orarul grupelor: {len(grupe.pagini)} pagini capturate")

    progres.incepe(2)
    url = rezolva_link(c.url_profesori)
    if url != c.url_profesori:
        progres(f"linkul profesorilor duce la {url}")
    profesori = captureaza_orar(url, OptiuniCaptura(director=radacina / "profesori"), progres)
    raport += profesori.avertismente
    progres(f"orarul profesorilor: {len(profesori.pagini)} pagini capturate")

    progres.incepe(3)
    progres("încarc dicționarul (săli, profesori, materii) și motorul OCR")
    with sesiune() as db:
        lexicon = Lexicon.din_baza(db)
    motor = RapidOCR()

    randuri: list[CitireRand] = []
    sali_tabel: list[tuple[str, int | None]] = []
    n = len(grupe.pagini)
    progres(f"citesc {n} pagini", 0, n)
    for i, pagina in enumerate(grupe.pagini, 1):
        try:
            citita = citeste_fisier(pagina.cale, motor, lexicon)
        except EroareSegmentare:
            if i <= PAGINI_INTRODUCERE and not sali_tabel:
                # Lista oficială a sălilor vine înaintea oricărei celule: cu ea, sălile din orar
                # se recunosc și pe o bază goală, iar la „Aplică” se completează locurile.
                tabel = _tabelul_salilor(pagina.cale, motor, progres, i, n)
                if tabel:
                    sali_tabel = [(t.nume, t.locuri) for t in tabel]
                    lexicon = imbina(lexicon, Lexicon(sali=[nume for nume, _ in sali_tabel]))
                    fara = sum(1 for _, loc in sali_tabel if loc is None)
                    progres(
                        f"pagina {i} din {n}: tabelul sălilor · {len(sali_tabel)} săli"
                        + (f", {fara} fără număr de locuri" if fara else ""),
                        i, n,
                    )
                    continue
            progres(f"pagina {i} din {n}: fără tabel de orar (copertă sau anunț), sărită", i, n)
            continue
        if not citita.titlu.strip():
            raport.append(f"{pagina.cale.name}: pagină fără titlu, sărită")
            progres(f"pagina {i} din {n}: fără titlu, sărită", i, n)
            continue
        noi = randuri_din_pagina(citita, str(pagina.cale.relative_to(radacina)))
        randuri += noi
        nesigure = sum(1 for r in noi if r.nesigure)
        progres(
            f"pagina {i} din {n}: {noi[0].formatiune if noi else citita.titlu.strip()} · {len(noi)} activități"
            + (f", {nesigure} cu câmpuri nesigure" if nesigure else "")
            + f" · {len(randuri)} în total",
            i, n,
        )
    if not randuri:
        raise RuntimeError("orarul grupelor nu are nicio pagină citibilă")
    uniformizate = uniformizeaza_materiile(randuri)
    if uniformizate:
        progres(f"am uniformizat {uniformizate} grafii ale aceleiași materii (confuzii I/l, O/0 ale fontului)")

    progres.incepe(4)
    index = citeste_orarul_profesorilor([p.cale for p in profesori.pagini], motor, lexicon, progres)
    if not index.nume:
        raise RuntimeError("orarul profesorilor nu are nicio pagină citibilă")
    progres(f"am citit orarul a {len(index.nume)} profesori; îi potrivesc pe activitățile grupelor")
    raport += aplica_pe_randuri(randuri, index).ca_text()
    raport += index.avertismente
    if not sali_tabel:
        raport.append("tabelul sălilor nu a fost găsit în primele pagini; locurile sălilor nu se completează")

    if c.url_tutoriate:
        progres.incepe(ETAPA_TUTORIATE)
        randuri += _citeste_tutoriate(c, radacina, motor, lexicon, progres, raport)

    # La urmă, după toți pașii automați: ce s-a corectat la importurile trecute (vezi `memorie`).
    from .memorie import Memorie, Tinta, aplica_memoria

    # cântărită pentru citirea asta: corecturile recente și din aceeași perioadă contează mai mult
    with sesiune() as db:
        memorie = Memorie.din_baza(db, Tinta(c.an_univ, c.semestru, _acum()))
    statistici = aplica_memoria(randuri, memorie)
    progres(statistici.ca_text())
    raport.append(statistici.ca_text())
    return randuri, raport, sali_tabel


def _citeste_tutoriate(c: CitireWeb, radacina: Path, motor, lexicon, progres: Jurnal, raport: list[str]) -> list[CitireRand]:  # noqa: ANN001
    from .captura import OptiuniCaptura, captureaza_orar
    from .ocr import citeste_fisier
    from .segmentare import EroareSegmentare
    from .tutoriate import parse_titlu_tutoriat, randuri_tutoriate

    url = rezolva_link(c.url_tutoriate or "")
    if url != c.url_tutoriate:
        progres(f"linkul tutoriatelor duce la {url}")
    captura = captureaza_orar(url, OptiuniCaptura(director=radacina / "tutoriate"), progres)
    raport += captura.avertismente
    randuri: list[CitireRand] = []
    n = len(captura.pagini)
    for i, pagina in enumerate(captura.pagini, 1):
        try:
            citita = citeste_fisier(pagina.cale, motor, lexicon)
        except EroareSegmentare:
            progres(f"tutoriate, pagina {i} din {n}: fără tabel, sărită", i, n)
            continue
        noi = randuri_tutoriate(citita, str(pagina.cale.relative_to(radacina)))
        titlu = noi[0].formatiune if noi else citita.titlu.strip()
        if noi and parse_titlu_tutoriat(titlu) is None:
            raport.append(f"tutoriate, {pagina.cale.name}: titlul {titlu!r} nu spune seria; corectează-l în coadă")
        randuri += noi
        progres(f"tutoriate, pagina {i} din {n}: {titlu} · {len(noi)} ședințe", i, n)
    progres(f"orarul tutoriatelor: {len(randuri)} ședințe citite")
    return randuri


def executa(id_citire: int) -> None:
    with sesiune() as db:
        c = db.get(CitireWeb, id_citire)
        assert c is not None
        db.expunge(c)
    jurnal = Jurnal(lambda **v: _scrie(id_citire, **v), etape_citire(bool(c.url_tutoriate)))
    try:
        randuri, raport, sali_tabel = citeste(c, jurnal)
        jurnal(f"salvez {len(randuri)} activități pentru verificare")
        with sesiune() as db:
            for r in randuri:
                r.id_citire = id_citire
            db.add_all(randuri)
            db.execute(
                update(CitireWeb)
                .where(CitireWeb.id_citire == id_citire)
                .values(
                    stare="gata", progres=f"{len(randuri)} activități citite",
                    raport="\n".join(raport), terminat_la=_acum(), etapa=None, pas=None, total=None,
                    sali_tabel=json.dumps(sali_tabel, ensure_ascii=False) if sali_tabel else None,
                )
            )
            db.commit()
    except Exception as e:  # noqa: BLE001  # orice eșec ajunge la admin, nu oprește serviciul
        log.error("citirea %s a eșuat:\n%s", id_citire, traceback.format_exc())
        try:
            jurnal(f"eroare: {str(e)[:300] or type(e).__name__}")
        except Exception:  # noqa: BLE001  # jurnalul nu are voie să ascundă eroarea
            pass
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
