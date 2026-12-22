"""Acoperirea: ținta e ca toți studenții grupelor țintă să poată ajunge la un tutoriat; ce nu
se poate rămâne „de gestionat manual” (responsabilii / CD-DD), cu grupele rămase numite."""
from __future__ import annotations

import pytest

from app.tutoriate.planificare import GrupaTinta, Pozitie, Sedinta, Tutor, acoperire_pozitie, planifica

from .test_planificare import SLOTURI, TOATE, ZILE, _inst


def test_acoperirea_e_ponderata_cu_studentii():
    g1 = GrupaTinta(1, "G1", 80, ocupat=frozenset({("Luni", 8)}))
    g2 = GrupaTinta(2, "G2", 20)
    p = Pozitie(10, "M", 1, (1,), grupe=(g1, g2))
    a = acoperire_pozitie(p, [Sedinta(10, 1, "Luni", 8)])
    assert (a.procent, a.grupe_neacoperite, a.de_gestionat) == (20.0, ["G1"], True)
    b = acoperire_pozitie(p, [Sedinta(10, 1, "Marti", 8)])
    assert (b.procent, b.de_gestionat) == (100.0, False)


def _grupe(n: int, libere: list[frozenset]) -> tuple[GrupaTinta, ...]:
    """n grupe de câte 10 studenți; grupa i e liberă doar în sloturile libere[i]."""
    return tuple(GrupaTinta(i, f"G{i}", 10, ocupat=TOATE - libere[i]) for i in range(n))


def _slot(k: int) -> frozenset:
    z, s = ZILE[k // len(SLOTURI)], SLOTURI[k % len(SLOTURI)]
    return frozenset({(z, s)})


@pytest.mark.parametrize("nr", [1, 2, 3])
def test_grupele_care_nu_incap_raman_de_gestionat_manual(nr):
    # 10 grupe; 7 libere în același slot, restul fiecare în alt slot: nr tutoriate nu le acoperă pe toate
    comun = _slot(0)
    libere = [comun if i < 7 else _slot(1 + i) for i in range(10)]
    p = Pozitie(10, "ProgAlgo", nr, tuple(range(nr)), grupe=_grupe(10, libere))
    r = planifica(_inst([p], [Tutor(t, f"T{t}") for t in range(nr)]), timp=20)
    a = r.acoperire[0]
    assert not r.fezabil and a.de_gestionat and len(a.grupe_neacoperite) == 3 - (nr - 1)
    assert "de gestionat manual" in r.mesaj and "ProgAlgo (" in r.mesaj


def test_cand_toate_grupele_pot_fi_acoperite_planul_e_complet():
    # 2 tutoriate, 4 grupe: două libere doar în slotul 0, două doar în slotul 1
    libere = [_slot(0), _slot(0), _slot(1), _slot(1)]
    p = Pozitie(10, "ProgAlgo", 2, (0, 1), grupe=_grupe(4, libere))
    r = planifica(_inst([p], [Tutor(0, "A"), Tutor(1, "B")]), timp=10)
    a = r.acoperire[0]
    assert r.fezabil and a.procent == 100.0 and not a.de_gestionat


def test_fara_solutie_numeste_grupele_care_nu_incap():
    libere = [_slot(0), _slot(0), _slot(5), _slot(9)]
    p = Pozitie(10, "Analiza", 1, (0,), grupe=_grupe(4, libere))
    r = planifica(_inst([p], [Tutor(0, "Ana")]), timp=10)
    a = r.acoperire[0]
    assert not r.fezabil and a.procent == 50.0 and sorted(a.grupe_neacoperite) == ["G2", "G3"]
    assert "Analiza (G2, G3)" in r.mesaj or "Analiza (G3, G2)" in r.mesaj


def test_materia_fara_candidati_e_de_gestionat_manual():
    g = GrupaTinta(1, "G1", 10)
    fara = Pozitie(11, "Algebra", 1, (), grupe=(g,))
    cu = Pozitie(10, "Analiza", 1, (0,), grupe=(g,))
    r = planifica(_inst([cu, fara], [Tutor(0, "Ana")]), timp=10)
    a = next(x for x in r.acoperire if x.id_pozitie == 11)
    assert a.de_gestionat and a.motiv == "fără candidați" and "Algebra" in r.mesaj
