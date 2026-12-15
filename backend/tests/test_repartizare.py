"""Repartizarea profesorilor din echipe (date pure)."""
from __future__ import annotations

from collections import Counter

from app.generator.repartizare import Candidat, DeRepartizat, repartizeaza

ECHIPA = [Candidat(1), Candidat(2), Candidat(3)]


def _lab(i: int, grupa: int, linie: int = 10, materie: int = 7, ore: float = 2) -> DeRepartizat:
    return DeRepartizat(i, linie, ore, grupa, materie)


def test_imparte_egal_in_echipa():
    acts = [_lab(i, 100 + i) for i in range(4)]
    r = repartizeaza(acts, {10: ECHIPA}, {}, {1: 60, 2: 60, 3: 60})
    assert not r.neatribuite
    assert sorted(Counter(r.alocari.values()).values()) == [1, 1, 2]


def test_max_ore_si_echipa_epuizata():
    echipa = [Candidat(1, max_ore=2), Candidat(2, max_ore=2)]
    acts = [_lab(i, 100 + i) for i in range(3)]
    r = repartizeaza(acts, {10: echipa}, {}, {1: 60, 2: 60})
    assert len(r.alocari) == 2 and len(set(r.alocari.values())) == 2
    assert r.neatribuite == [2]


def test_acelasi_profesor_la_seminar_si_laborator():
    lab = [_lab(i, 100 + i, linie=10) for i in range(3)]
    sem = [_lab(10 + i, 100 + i, linie=11) for i in range(3)]
    r = repartizeaza(lab + sem, {10: ECHIPA, 11: ECHIPA}, {}, {1: 60, 2: 60, 3: 60})
    for i in range(3):
        assert r.alocari[i] == r.alocari[10 + i]


def test_incarcarea_existenta_si_disponibilitatea():
    # profesorul 2 e disponibil o singură oră: nu primește laboratorul de 2 ore cât au alții loc;
    # la egalitate în echipă, primul îl ia cel mai puțin încărcat față de disponibilitate
    acts = [_lab(i, 100 + i) for i in range(2)]
    r = repartizeaza(acts, {10: [Candidat(1), Candidat(2), Candidat(3)]}, {1: 20}, {1: 60, 2: 1, 3: 60})
    assert r.alocari == {0: 3, 1: 1}
    assert not r.supraincarcati
    # dacă nu încape nicăieri, tot se alege cineva, iar raportul îl arată
    r = repartizeaza([_lab(0, 100, ore=4)], {10: [Candidat(2)]}, {}, {2: 2})
    assert r.alocari == {0: 2} and r.supraincarcati == [2]


def test_bisaptamanal_conteaza_pe_jumatate():
    acts = [_lab(i, 100 + i, ore=1) for i in range(2)]
    r = repartizeaza(acts, {10: [Candidat(1, max_ore=2)]}, {}, {1: 60})
    assert len(r.alocari) == 2
