"""#29: modelul CP-SAT de planificare, pe instanțe mici cu soluție cunoscută."""
from __future__ import annotations

import time

from app.tutoriate.planificare import GrupaTinta, Instanta, Pozitie, Sedinta, Tutor, evalueaza, planifica

ZILE = ("Luni", "Marti", "Miercuri", "Joi", "Vineri")
SLOTURI = (8, 10, 12, 14, 16, 18)
TOATE = frozenset((z, s) for z in ZILE for s in SLOTURI)


def _inst(pozitii, tutori, **v) -> Instanta:
    return Instanta(zile=ZILE, sloturi=SLOTURI, pozitii=pozitii, tutori={t.id: t for t in tutori}, **v)


def test_un_singur_slot_posibil_e_ales():
    liber = frozenset({("Marti", 14)})
    t = Tutor(1, "Ana", nu_pot=TOATE - liber)
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 1, (1,))], [t]), timp=10)
    assert r.fezabil and r.sedinte == [Sedinta(10, 1, "Marti", 14)]


def test_fiecare_pozitie_primeste_exact_nr_tutoriate():
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 3, (1, 2))], [Tutor(1, "Ana"), Tutor(2, "Bogdan")]), timp=10)
    assert r.fezabil and len(r.sedinte) == 3
    assert len({(s.zi, s.slot) for s in r.sedinte}) == 3


def test_tutorul_nu_e_in_doua_locuri_si_evita_nu_prefer_si_orele_lui():
    ocupat = frozenset((z, s) for z in ZILE for s in SLOTURI if s != 10)
    t = Tutor(1, "Ana", ocupat=ocupat, nu_prefer=frozenset({("Luni", 10), ("Marti", 10)}))
    pozitii = [Pozitie(10, "ProgAlgo", 1, (1,)), Pozitie(11, "Analiza", 1, (1,))]
    r = planifica(_inst(pozitii, [t]), timp=10)
    assert r.fezabil
    sloturi = [(s.zi, s.slot) for s in r.sedinte]
    assert len(set(sloturi)) == 2 and all(s == 10 for _, s in sloturi)
    assert not set(sloturi) & t.nu_prefer
    assert len({z for z, _ in sloturi}) == 2  # zile diferite (fără zi aglomerată)


def test_evita_orele_grupelor_tinta_si_orele_tarzii():
    grupa = GrupaTinta(1, "Grupa 131", 30, ocupat=TOATE - frozenset({("Joi", 12)}))
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 1, (1,), grupe=(grupa,))], [Tutor(1, "Ana")]), timp=10)
    assert r.sedinte == [Sedinta(10, 1, "Joi", 12)]
    assert r.penalizare == 0


def test_sedinta_fixata_ramane():
    fix = Sedinta(10, 1, "Vineri", 18)
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 1, (1,))], [Tutor(1, "Ana")], fixate=[fix]), timp=10)
    assert r.sedinte == [fix]
    assert r.penalizare == evalueaza(_inst([Pozitie(10, "ProgAlgo", 1, (1,))], [Tutor(1, "Ana")]), [fix]) > 0


def test_fara_solutie_intoarce_raport_nu_exceptie():
    t = Tutor(1, "Ana", nu_pot=TOATE - frozenset({("Luni", 8)}))
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 2, (1,))], [t]), timp=10)
    assert not r.fezabil
    assert "ProgAlgo: 1 din 2" in r.mesaj
    assert len(r.sedinte) == 1


def test_fixata_imposibila_e_raportata():
    t = Tutor(1, "Ana", nu_pot=frozenset({("Luni", 8)}))
    r = planifica(_inst([Pozitie(10, "ProgAlgo", 1, (1,))], [t], fixate=[Sedinta(10, 1, "Luni", 8)]), timp=10)
    assert not r.fezabil and "Ana nu poate" in r.mesaj


def test_rulare_tipica_sub_60_de_secunde():
    """30 de poziții, 60 de tutori, disponibilități și grupe țintă variate."""
    tutori = [
        Tutor(i, f"T{i}", nu_pot=frozenset((z, s) for k, (z, s) in enumerate(sorted(TOATE)) if (k + i) % 4 == 0),
              nu_prefer=frozenset((z, s) for k, (z, s) in enumerate(sorted(TOATE)) if (k + i) % 7 == 0),
              ocupat=frozenset((z, s) for k, (z, s) in enumerate(sorted(TOATE)) if (k * 3 + i) % 5 == 0))
        for i in range(60)
    ]
    pozitii = [
        Pozitie(100 + j, f"M{j}", 1 + j % 3, (2 * j, 2 * j + 1), grupe=tuple(
            GrupaTinta(1000 * j + g, f"G{j}.{g}", 25,
                       ocupat=frozenset((z, s) for k, (z, s) in enumerate(sorted(TOATE)) if (k + g + j) % 3 == 0))
            for g in range(6)
        ))
        for j in range(30)
    ]
    start = time.monotonic()
    r = planifica(_inst(pozitii, tutori), timp=55)
    assert time.monotonic() - start < 60
    assert r.fezabil and len(r.sedinte) == sum(p.nr_tutoriate for p in pozitii)
