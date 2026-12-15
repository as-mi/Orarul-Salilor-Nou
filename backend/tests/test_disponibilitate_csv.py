"""Disponibilitatea din CSV: citirea fișierului și potrivirea numelor de profesori."""
from __future__ import annotations

import pytest

from app.generator.disponibilitate_csv import parseaza, potriveste
from app.importuri.csv_orar import EroareFisier

PROFI = [(1, "Stan F"), (2, "Popescu Ion"), (3, "Popescu Ioana"), (4, "Ionescu V")]


def test_parseaza_formate():
    f = parseaza(
        "Profesor,Zi,De la,Până la,Stare\n"
        "Stan F,Marți,8:00,10:30,\n"
        "Stan F,lu,18,20,preferat\n"
        "Popescu Ion,,,,disponibil\n"
    )
    assert not f.probleme
    r = f.randuri
    assert (r[0].zi, r[0].de_la, r[0].pana_la, r[0].stare) == ("Marti", 8, 11, "indisponibil")
    assert (r[1].zi, r[1].stare) == ("Luni", "preferat")
    assert r[2].zi is None and r[2].stare == "disponibil"


def test_parseaza_probleme_pe_linii():
    f = parseaza("profesor;zi;de_la;pana_la;stare\nX;Sambata;8;10;\nX;Luni;12;10;\nX;Luni;8;9;poate\n;Luni;8;9;\n")
    assert [(p.linie, p.coloana) for p in f.probleme] == [(2, "zi"), (3, "pana_la"), (4, "stare"), (5, "profesor")]
    with pytest.raises(EroareFisier):
        parseaza("nume;ora\nX;8\n")


def test_potriveste_titluri_ordine_initiale():
    assert potriveste("Conf. dr. Ion Popescu", PROFI) == [2]
    assert potriveste("Florin Stan", PROFI) == [1]
    assert potriveste("V. Ionescu", PROFI) == [4]
    assert sorted(potriveste("Popescu I", PROFI)) == [2, 3]  # ambiguu
    assert potriveste("Necunoscut Z", PROFI) == []
