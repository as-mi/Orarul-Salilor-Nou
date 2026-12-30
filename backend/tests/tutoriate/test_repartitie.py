"""Repartiția tutorilor de către solver: candidații, preferința de serie (mai slabă decât
acoperirea), alocările manuale și împărțirea muncii."""
from __future__ import annotations

from app.tutoriate.planificare import (
    GrupaTinta, Pozitie, Tutor, evalueaza, planifica, potriviri_engleza, potriviri_serie, tutoriate,
)

from .test_planificare import TOATE, _inst


def _doar(*sloturi) -> frozenset:
    """Ocupat peste tot, în afară de sloturile date."""
    return frozenset(TOATE - set(sloturi))


A, B = ("Luni", 10), ("Marti", 12)


def test_prefera_tutorii_din_seria_grupei():
    grupe = (GrupaTinta(13, "Seria 13", 30, serie="INFO|3"), GrupaTinta(14, "Seria 14", 30, serie="INFO|4"))
    tutori = [Tutor(23, "T23", serie="INFO|3"), Tutor(24, "T24", serie="INFO|4"), Tutor(99, "Altul")]
    p = Pozitie(1, "ProgAlgo", 2, (23, 24, 99), grupe=grupe)
    inst = _inst([p], tutori)
    r = planifica(inst, timp=10)
    # toți trei țin (cât mai mulți tutori), dar fiecare tutoriat are tutorele seriei
    assert r.fezabil and {s.id_tutor for s in r.sedinte} == {23, 24, 99} and len(tutoriate(r.sedinte)) == 2
    assert potriviri_serie(inst, p, r.sedinte) == (["Seria 13", "Seria 14"], [])


def test_acoperirea_e_mai_importanta_decat_seria():
    # Seria 14 e liberă doar în A; tutorele din seria ei poate doar în B
    grupe = (GrupaTinta(13, "Seria 13", 30, ocupat=_doar(A, B), serie="INFO|3"),
             GrupaTinta(14, "Seria 14", 30, ocupat=_doar(A), serie="INFO|4"))
    tutori = [Tutor(24, "T24", nu_pot=_doar(B), serie="INFO|4"), Tutor(23, "T23", nu_pot=_doar(A), serie="INFO|3")]
    p = Pozitie(1, "ProgAlgo", 1, (23, 24), grupe=grupe)
    r = planifica(_inst([p], tutori), timp=10)
    assert r.fezabil and [(s.id_tutor, s.zi, s.slot) for s in r.sedinte] == [(23, *A)]
    assert not r.acoperire[0].grupe_neacoperite


def test_doua_tutoriate_trei_serii_se_acopera_toate_grupele():
    grupe = tuple(GrupaTinta(n, f"Seria {n}", 30, serie=f"INFO|{n % 10}") for n in (13, 14, 15))
    tutori = [Tutor(20 + n % 10, f"T{20 + n % 10}", serie=f"INFO|{n % 10}") for n in (13, 14, 15)]
    p = Pozitie(1, "ProgAlgo", 2, tuple(t.id for t in tutori), grupe=grupe)
    r = planifica(_inst([p], tutori), timp=10)
    assert r.fezabil and len(tutoriate(r.sedinte)) == 2 and r.acoperire[0].procent == 100.0


def test_tutorul_alocat_de_mana_tine_macar_o_sedinta():
    p = Pozitie(1, "ProgAlgo", 1, (0, 1), obligatorii=(1,))
    r = planifica(_inst([p], [Tutor(0, "A"), Tutor(1, "B")]), timp=10)
    assert r.fezabil and 1 in {s.id_tutor for s in r.sedinte}


def test_munca_se_imparte_intre_tutori():
    pozitii = [Pozitie(i, f"M{i}", 1, (0, 1)) for i in (1, 2)]
    r = planifica(_inst(pozitii, [Tutor(0, "A"), Tutor(1, "B")]), timp=10)
    assert r.fezabil and {s.id_tutor for s in r.sedinte} == {0, 1}


def test_grupele_in_engleza_primesc_un_tutore_care_preda_in_engleza():
    # Seria 33 (INFO-EN) e liberă doar în A, Seria 34 (INFO) doar în B. Tutorele din seria 33 nu
    # predă în engleză; preferința pentru engleză e mai tare decât cea de serie.
    grupe = (GrupaTinta(33, "Seria 33", 30, ocupat=_doar(A), serie="INFO|3", engleza=True),
             GrupaTinta(34, "Seria 34", 30, ocupat=_doar(B), serie="INFO|4"))
    tutori = [Tutor(1, "RO", nu_pot=_doar(A, B), serie="INFO|3"), Tutor(2, "EN", nu_pot=_doar(A, B), engleza=True)]
    p = Pozitie(1, "ProgAlgo", 2, (1, 2), grupe=grupe)
    inst = _inst([p], tutori)
    r = planifica(inst, timp=10)
    assert r.fezabil and {(s.id_tutor, s.zi, s.slot) for s in r.sedinte} == {(2, *A), (1, *B)}
    assert potriviri_engleza(inst, p, r.sedinte) == (["Seria 33"], [])
    # evaluarea dă aceeași penalizare ca solverul
    assert evalueaza(inst, r.sedinte) == r.penalizare
