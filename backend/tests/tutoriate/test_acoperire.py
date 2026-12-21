"""#30: acoperirea minimă pe materie (80% / 90% / 95%)."""
from __future__ import annotations

import pytest

from app.domain.tutoriate import prag_implicit
from app.tutoriate.planificare import GrupaTinta, Pozitie, Sedinta, Tutor, acoperire_pozitie, planifica

from .test_planificare import SLOTURI, TOATE, ZILE, _inst

PRAGURI = (80, 90, 95)


def test_pragul_dupa_numarul_de_tutoriate():
    assert [prag_implicit(n, PRAGURI) for n in (1, 2, 3, 5)] == [80, 90, 95, 95]


def test_acoperirea_e_ponderata_cu_studentii():
    g1 = GrupaTinta(1, "G1", 80, ocupat=frozenset({("Luni", 8)}))
    g2 = GrupaTinta(2, "G2", 20)
    p = Pozitie(10, "M", 1, (1,), grupe=(g1, g2), prag=80)
    a = acoperire_pozitie(p, [Sedinta(10, 1, "Luni", 8)])
    assert (a.procent, a.grupe_neacoperite, a.sub_prag) == (20.0, ["G1"], True)
    assert acoperire_pozitie(p, [Sedinta(10, 1, "Marti", 8)]).procent == 100.0


def _grupe(n: int, libere: list[frozenset]) -> tuple[GrupaTinta, ...]:
    """n grupe de câte 10 studenți; grupa i e liberă doar în sloturile libere[i]."""
    return tuple(GrupaTinta(i, f"G{i}", 10, ocupat=TOATE - libere[i]) for i in range(n))


def _slot(k: int) -> frozenset:
    z, s = ZILE[k // len(SLOTURI)], SLOTURI[k % len(SLOTURI)]
    return frozenset({(z, s)})


# fiecare grupă are un singur slot liber, diferit: n ședințe acoperă cel mult n grupe
@pytest.mark.parametrize("nr,prag,grupe_cu_slot_comun,fezabil", [
    # 1 tutoriat, prag 80: 8 din 10 grupe libere în același slot → 80% (la prag)
    (1, 80, 8, True),
    (1, 80, 7, False),
    # 2 tutoriate, prag 90: 9 grupe acoperite din 10 cu două sloturi
    (2, 90, 8, True),
    (2, 90, 7, False),
    # 3 tutoriate, prag 95: 19 din 20 de grupe
    (3, 95, 17, True),
    (3, 95, 16, False),
])
def test_materie_cu_unul_doua_sau_trei_tutoriate_la_si_sub_prag(nr, prag, grupe_cu_slot_comun, fezabil):
    n = 20 if nr == 3 else 10
    comun = _slot(0)
    libere = [comun if i < grupe_cu_slot_comun else _slot(1 + i) for i in range(n)]
    tutori = [Tutor(t, f"T{t}") for t in range(nr)]
    p = Pozitie(10, "ProgAlgo", nr, tuple(range(nr)), grupe=_grupe(n, libere), prag=prag)
    r = planifica(_inst([p], tutori), timp=20)
    assert r.fezabil is fezabil, r.mesaj
    if fezabil:
        assert r.acoperire[0].procent >= prag
    else:
        a = r.acoperire[0]
        assert a.sub_prag and a.grupe_neacoperite
        assert "cel mult" in r.mesaj and "nu încap" in r.mesaj


def test_fara_solutie_raporteaza_acoperirea_maxima_si_grupele_care_nu_incap():
    libere = [_slot(0), _slot(0), _slot(5), _slot(9)]
    p = Pozitie(10, "Analiza", 1, (0,), grupe=_grupe(4, libere), prag=80)
    r = planifica(_inst([p], [Tutor(0, "Ana")]), timp=10)
    assert not r.fezabil
    a = r.acoperire[0]
    assert a.procent == 50.0 and sorted(a.grupe_neacoperite) == ["G2", "G3"]
    assert "Analiza: cel mult 50% din 80%" in r.mesaj
