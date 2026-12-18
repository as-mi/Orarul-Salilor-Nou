"""Memoria corecturilor: citirea învață din ce a corectat adminul înainte de import.

De ce
-----
OCR-ul și vocabularul greșesc sistematic la aceleași lucruri: aceeași celulă din același PDF
iese la fel de fiecare dată (`Mcovei B`, un titlu cu `l` în loc de `1`, `Popescu A` pus pe
profesorul greșit). Adminul le corectează în coada de verificare; fără memorie, la citirea
următoare le corectează din nou.

Cum
---
1. La citire (`aplica_memoria`), după toți pașii automați, fiecare rând își păstrează în `CITIT`
   ce a dat citirea automată. Apoi, câmp cu câmp, memoria caută acea valoare citită:
   - dacă a fost corectată constant în același fel, pune corectura;
   - dacă o valoare nesigură a fost confirmată constant așa cum e, nu o mai marchează nesigură.
2. La „Aplică” (`invata`), pentru rândurile importate (nu cele omise), compară `CITIT` cu rândul
   final: fiecare diferență e o corectură, fiecare câmp nesigur lăsat neschimbat e o confirmare.
   Ce învață o citire se rescrie la fiecare „Aplică” al ei (nu se numără de două ori).

Ponderarea în timp
------------------
Corecturile sunt o serie de timp: orarul (și PDF-ul din care se citește) se schimbă de la un
semestru la altul, deci o corectură veche spune mai puțin decât una recentă. Fiecare observație
are o greutate, relativă la citirea pentru care se propune:

    greutate = apariții · 0.5^(vechime / TIMP_INJUMATATIRE) · relevanța perioadei

- declinul exponențial e netezirea exponențială (EWMA) în timp continuu: ponderile scad
  geometric cu vechimea, iar o corectură repetată recent cântărește cât mai multe vechi;
- relevanța perioadei: același an universitar și același semestru (1), același an, alt
  semestru (0.5), alt an (0.25) — același PDF, revizuit, repetă aceleași greșeli.

Voturile, cota variantei câștigătoare și susținerea se calculează pe greutăți.

Prudența
--------
O corectură slab susținută se pune, dar câmpul rămâne nesigur: adminul o vede în coadă,
precompletată. Devine sigură abia când e susținută (greutate destulă, sau în mai multe citiri)
și aproape fără contraziceri. Ce e foarte vechi și dintr-o altă perioadă nu mai propune nimic.
Profesorul se învață și pe materie (`Popescu A` la BD poate fi altcineva decât la Algebră).
Orice corectură învățată se poate șterge din panou.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.models import CitireRand, CitireWeb, CorecturaOcr
from ..db.vocabular import CAMPURI_INVATATE

__all__ = ["Memorie", "Observatie", "Propunere", "Tinta", "aplica_memoria", "invata", "fotografie", "relevanta"]

#: Ordinea în care se aplică: materia înaintea profesorului, care se învață pe materie.
ORDINE = ("formatiune", "materie", "sala", "tip", "frecventa", "saptamani", "semigrupa", "sectiune", "profesor")
assert set(ORDINE) == set(CAMPURI_INVATATE)

#: Sub cota asta (greutatea variantei câștigătoare din toată greutatea), memoria nu propune nimic.
COTA_PROPUNERE = 0.6
#: Peste cota asta și cu destulă susținere, propunerea e sigură (câmpul iese din „nesigure”).
COTA_SIGURA = 0.8
#: Susținerea unei propuneri sigure: greutatea asta (≈ 3 apariții recente în aceeași perioadă),
#: sau cel puțin GREUTATE_CITIRI_SIGURE adunată din MIN_CITIRI_SIGURE citiri diferite.
GREUTATE_SIGURA = 2.5
MIN_CITIRI_SIGURE = 2
GREUTATE_CITIRI_SIGURE = 1.0
#: Sub greutatea asta, o variantă nu se propune deloc (prea veche, din altă perioadă).
GREUTATE_MINIMA = 0.1

#: Declinul în timp: o corectură pierde jumătate din greutate în atâtea zile.
TIMP_INJUMATATIRE_ZILE = 365
#: Relevanța perioadei în care a fost învățată, față de citirea pentru care se propune.
RELEVANTA_SEMESTRU = 1.0  # același an universitar și același semestru
RELEVANTA_AN = 0.5  # același an universitar, alt semestru
RELEVANTA_ALT_AN = 0.25


@dataclass(frozen=True)
class Tinta:
    """Citirea pentru care se propun corecturile: perioada ei și momentul."""

    an_univ: str
    semestru: int
    acum: datetime


@dataclass(frozen=True)
class Observatie:
    """O înregistrare din CORECTURA_OCR, cu perioada și momentul citirii din care vine."""

    camp: str
    citit: str
    corect: str
    context: str
    nr: int
    id_citire: int
    an_univ: str | None = None
    semestru: int | None = None
    moment: datetime | None = None


def relevanta(o: Observatie, tinta: Tinta | None) -> float:
    """Cât contează o observație pentru citirea `tinta` (0..1]: declin exponențial în timp ×
    relevanța perioadei. Fără țintă sau fără perioadă cunoscută, 1."""
    if tinta is None or o.an_univ is None:
        return 1.0
    perioada = (
        (RELEVANTA_SEMESTRU if o.semestru == tinta.semestru else RELEVANTA_AN)
        if o.an_univ == tinta.an_univ
        else RELEVANTA_ALT_AN
    )
    if o.moment is None:
        return perioada
    zile = max((tinta.acum - o.moment).total_seconds(), 0.0) / 86400
    return perioada * 0.5 ** (zile / TIMP_INJUMATATIRE_ZILE)


def _n(text: str | None) -> str:
    return " ".join((text or "").split())


def _context(camp: str, materie: str) -> str:
    return _n(materie) if camp == "profesor" else ""


@dataclass(frozen=True)
class Propunere:
    corect: str
    sigur: bool
    #: Greutatea variantei alese și greutatea tuturor variantelor (vezi `relevanta`).
    greutate: float
    total: float

    @property
    def cota(self) -> float:
        return self.greutate / self.total if self.total else 0.0


@dataclass
class _Voturi:
    #: corect -> greutate; corect -> citirile în care a apărut
    greutati: defaultdict = field(default_factory=lambda: defaultdict(float))
    citiri: dict[str, set[int]] = field(default_factory=lambda: defaultdict(set))

    def adauga(self, corect: str, greutate: float, id_citire: int) -> None:
        self.greutati[corect] += greutate
        self.citiri[corect].add(id_citire)


class Memorie:
    """Corecturile învățate, grupate pe (câmp, valoare citită) și pe context, cântărite
    pentru citirea `tinta` (vezi `relevanta`)."""

    def __init__(self, inregistrari: Iterable[Observatie | tuple] = (), tinta: Tinta | None = None) -> None:
        self.tinta = tinta
        # (camp, citit) -> context -> voturi; contextul "" adună toate contextele
        self._voturi: dict[tuple[str, str], dict[str, _Voturi]] = defaultdict(lambda: defaultdict(_Voturi))
        for x in inregistrari:
            o = x if isinstance(x, Observatie) else Observatie(*x)
            greutate = o.nr * relevanta(o, tinta)
            pe_context = self._voturi[(o.camp, _n(o.citit))]
            pe_context[""].adauga(_n(o.corect), greutate, o.id_citire)
            if o.context:
                pe_context[_n(o.context)].adauga(_n(o.corect), greutate, o.id_citire)

    @classmethod
    def din_baza(cls, db: Session, tinta: Tinta | None = None) -> Memorie:
        """Toată memoria, cântărită pentru citirea `tinta` (perioada și momentul ei)."""
        rows = db.execute(
            select(
                CorecturaOcr.camp, CorecturaOcr.citit, CorecturaOcr.corect, CorecturaOcr.context,
                CorecturaOcr.nr, CorecturaOcr.id_citire, CitireWeb.an_univ, CitireWeb.semestru, CitireWeb.creat_la,
            ).join(CitireWeb, CitireWeb.id_citire == CorecturaOcr.id_citire)
        )
        return cls((Observatie(*r) for r in rows), tinta)

    def __len__(self) -> int:
        return len(self._voturi)

    def propune(self, camp: str, citit: str, context: str = "") -> Propunere | None:
        """Ce s-a pus, de obicei, în locul valorii citite. None: nimic învățat, sau prea contradictoriu."""
        cheie = _n(citit)
        if not cheie or (camp, cheie) not in self._voturi:
            return None
        pe_context = self._voturi[(camp, cheie)]
        voturi = pe_context.get(_n(context)) if context else None
        voturi = voturi or pe_context[""]
        if not voturi.greutati:
            return None
        corect, greutate = max(voturi.greutati.items(), key=lambda kv: kv[1])
        total = sum(voturi.greutati.values())
        if greutate < GREUTATE_MINIMA or greutate / total < COTA_PROPUNERE:
            return None
        sustinut = greutate >= GREUTATE_SIGURA or (
            len(voturi.citiri[corect]) >= MIN_CITIRI_SIGURE and greutate >= GREUTATE_CITIRI_SIGURE
        )
        return Propunere(corect, greutate / total >= COTA_SIGURA and sustinut, greutate, total)


def fotografie(r: CitireRand) -> dict:
    """Ce a dat citirea automată pe rând (vezi CITIRE_RAND.CITIT)."""
    return {
        **{c: getattr(r, c) or "" for c in CAMPURI_INVATATE},
        "nesigure": [x for x in (r.nesigure or "").split(",") if x],
    }


@dataclass
class Statistici:
    corectate: int = 0  # câmpuri schimbate de memorie
    sigure: int = 0  # dintre ele, cele scoase din „nesigure”
    confirmate: int = 0  # câmpuri nesigure lăsate cum sunt, dar confirmate de memorie
    randuri: int = 0  # rânduri atinse

    def ca_text(self) -> str:
        if not (self.corectate or self.confirmate):
            return "memoria corecturilor: nimic de aplicat"
        bucati = []
        if self.corectate:
            bucati.append(f"{self.corectate} câmpuri corectate ({self.sigure} sigure)")
        if self.confirmate:
            bucati.append(f"{self.confirmate} câmpuri nesigure confirmate")
        return f"memoria corecturilor: {', '.join(bucati)}, pe {self.randuri} activități"


def aplica_memoria(randuri: Iterable[CitireRand], memorie: Memorie) -> Statistici:
    """Păstrează în `citit` ce a dat citirea, apoi pune ce a învățat memoria."""
    st = Statistici()
    for r in randuri:
        r.citit = json.dumps(fotografie(r), ensure_ascii=False)
        if not len(memorie):
            continue
        nesigure = [x for x in (r.nesigure or "").split(",") if x]
        invatate: list[str] = []
        for camp in ORDINE:
            valoare = getattr(r, camp) or ""
            p = memorie.propune(camp, valoare, _context(camp, r.materie))
            if p is None:
                continue
            if p.corect != _n(valoare):
                setattr(r, camp, p.corect)
                st.corectate += 1
                invatate.append(camp)
                if p.sigur:
                    st.sigure += 1
                    nesigure = [x for x in nesigure if x != camp]
                elif camp not in nesigure:
                    nesigure.append(camp)  # o singură corectură văzută: adminul o confirmă
            elif p.sigur and camp in nesigure:
                nesigure.remove(camp)
                st.confirmate += 1
                invatate.append(camp)
        if invatate:
            st.randuri += 1
            r.invatate = ",".join(invatate)[:120]
            r.nesigure = ",".join(nesigure)[:120]
    return st


def invata(db: Session, id_citire: int, randuri: Iterable[CitireRand], acum: datetime | None = None) -> int:
    """Rescrie ce învață citirea `id_citire` din rândurile ei importate. Întoarce câte perechi
    (câmp, citit → corect) a învățat. Nu face commit."""
    voturi: Counter[tuple[str, str, str, str]] = Counter()
    for r in randuri:
        if r.omis or not r.citit:
            continue
        try:
            citit = json.loads(r.citit)
        except ValueError:
            continue
        nesigure = set(citit.get("nesigure") or [])
        for camp in CAMPURI_INVATATE:
            inainte, dupa = _n(citit.get(camp)), _n(getattr(r, camp))
            if not inainte:
                continue  # o valoare lipsă nu are după ce fi recunoscută data viitoare
            if inainte != dupa or camp in nesigure:
                voturi[(camp, inainte[:200], dupa[:200], _context(camp, r.materie)[:200])] += 1
    db.execute(delete(CorecturaOcr).where(CorecturaOcr.id_citire == id_citire))
    acum = acum or datetime.now()
    db.add_all(
        CorecturaOcr(id_citire=id_citire, camp=camp, citit=citit, corect=corect, context=context, nr=nr, invatat_la=acum)
        for (camp, citit, corect, context), nr in voturi.items()
    )
    return len(voturi)
