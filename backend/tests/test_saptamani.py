from datetime import date

import pytest

from app.domain.an_universitar import an_universitar_al, ani_de_urmarit, stare_termen, valideaza_an
from app.domain.saptamani import (
    AncoraSaptamana,
    CalendarAcademic,
    Paritate,
    PerioadaAn,
    ce_lipseste,
    numeroteaza,
    parse_interval_saptamani,
    saptamani_pe_semestre,
    se_tine,
)

D = date


def an_complet() -> list[PerioadaAn]:
    """2026-2027: semestrul 1 începe joi, 1 octombrie; luni-miercuri se recuperează pe 21-23 dec."""
    return [
        PerioadaAn("didactica", D(2026, 10, 1), D(2026, 12, 20), 1, an="2026-2027"),
        PerioadaAn("didactica", D(2026, 12, 21), D(2026, 12, 23), 1, an="2026-2027"),
        PerioadaAn("vacanta", D(2026, 12, 24), D(2027, 1, 4), 1, an="2026-2027"),
        PerioadaAn("didactica", D(2027, 1, 5), D(2027, 1, 17), 1, an="2026-2027"),
        PerioadaAn("sesiune", D(2027, 1, 18), D(2027, 2, 14), 1, an="2026-2027"),
        PerioadaAn("didactica", D(2027, 2, 22), D(2027, 4, 25), 2, an="2026-2027"),
        PerioadaAn("vacanta", D(2027, 4, 26), D(2027, 5, 2), 2, an="2026-2027"),
        PerioadaAn("didactica", D(2027, 5, 3), D(2027, 6, 6), 2, an="2026-2027"),
        PerioadaAn("restante", D(2027, 9, 1), D(2027, 9, 14), None, an="2026-2027"),
        PerioadaAn("licenta", D(2027, 7, 1), D(2027, 7, 10), None, an="2026-2027"),
        # anii terminali termină mai devreme; nu schimbă numerotarea
        PerioadaAn("didactica", D(2027, 2, 22), D(2027, 5, 20), 2, an="2026-2027", pentru="terminali"),
    ]


def test_numerotare_cu_inceput_joi_si_completare():
    z = numeroteaza(an_complet())
    assert z[D(2026, 10, 1)] == 1
    assert z[D(2026, 10, 5)] == 2
    assert z[D(2026, 12, 14)] == 12
    assert z[D(2026, 12, 21)] == 1  # completarea săptămânii 1 nu avansează
    assert z[D(2027, 1, 5)] == 13  # vacanța nu se numără
    assert z[D(2027, 1, 11)] == 14
    assert D(2026, 12, 28) not in z  # vacanță: fără număr inventat


def test_semestrul_2_se_numara_separat_si_vacanta_nu_avanseaza():
    z = numeroteaza(an_complet())
    assert z[D(2027, 2, 22)] == 1
    assert z[D(2027, 4, 19)] == 9
    assert z[D(2027, 5, 3)] == 10


def test_saptamana_explicita_nu_avanseaza():
    p = [
        PerioadaAn("didactica", D(2026, 10, 5), D(2026, 10, 18), 1),
        PerioadaAn("didactica", D(2026, 10, 19), D(2026, 10, 25), 1, saptamana=7),
        PerioadaAn("didactica", D(2026, 10, 26), D(2026, 11, 1), 1),
    ]
    z = numeroteaza(p)
    assert z[D(2026, 10, 20)] == 7
    assert z[D(2026, 10, 26)] == 3


def test_ce_lipseste_si_terminali():
    assert ce_lipseste(an_complet()) == []
    doar_terminali = [PerioadaAn("licenta", D(2027, 7, 1), D(2027, 7, 2), pentru="terminali")]
    assert "perioada de licență" in ce_lipseste(doar_terminali)


def test_saptamani_pe_semestre_arata_cele_doua_intervale_ale_saptamanii_1():
    s1 = [s for s in saptamani_pe_semestre(an_complet()) if s.semestru == 1]
    prima = s1[0]
    assert prima.numar == 1 and prima.paritate is Paritate.IMPARA
    assert prima.intervale == ((D(2026, 10, 1), D(2026, 10, 4)), (D(2026, 12, 21), D(2026, 12, 23)))
    assert [s.numar for s in s1] == list(range(1, 15))


@pytest.mark.parametrize(
    ("text", "asteptat"),
    [
        ("sapt 1-7", set(range(1, 8))),
        ("sapt 2", {2}),
        ("sapt 8-14", set(range(8, 15))),
        ("sapt 1,3,5", {1, 3, 5}),
        ("s23", None),
        ("s20+21", None),
        ("25 mar, 29 apr", None),
        ("sapt 3-20", None),
        ("", None),
    ],
)
def test_parse_interval(text, asteptat):
    assert parse_interval_saptamani(text) == asteptat


def test_se_tine():
    cal = CalendarAcademic(perioade=an_complet())
    s3 = cal.saptamana(D(2026, 10, 14))
    assert s3.numar == 3 and s3.exact
    assert se_tine("SI", None, s3)
    assert not se_tine("SP", None, s3)
    assert se_tine(None, "sapt 1-7", s3)
    assert not se_tine(None, "sapt 8-14", s3)
    assert se_tine(None, "s23", s3)  # neinterpretabil → se afișează
    assert cal.saptamana(D(2026, 12, 28)) is None  # vacanță
    assert se_tine("SP", "sapt 8-14", None)  # fără săptămână: afișare conservatoare


def test_ancore_interpolare_si_aproximare():
    cal = CalendarAcademic(
        ancore=[AncoraSaptamana(D(2026, 3, 2), 3), AncoraSaptamana(D(2026, 3, 30), 7)]
    )
    assert cal.saptamana(D(2026, 3, 18)).numar == 5  # contiguu → exact
    cal2 = CalendarAcademic(
        ancore=[AncoraSaptamana(D(2026, 4, 6), 7), AncoraSaptamana(D(2026, 4, 20), 8)]
    )
    assert cal2.saptamana(D(2026, 4, 14)) is None  # vacanța de Paște: necunoscut
    s = cal2.saptamana(D(2026, 5, 4))
    assert s.numar == 10 and not s.exact
    assert cal2.saptamana(D(2026, 9, 1)) is None  # în afara 1..14


def test_structura_configurata_are_intaietate_fata_de_ancore():
    cal = CalendarAcademic(perioade=an_complet(), ancore=[AncoraSaptamana(D(2026, 10, 12), 9)])
    assert cal.saptamana(D(2026, 10, 12)).numar == 3


def test_an_universitar():
    assert an_universitar_al(D(2026, 9, 29)) == "2025-2026"
    assert an_universitar_al(D(2026, 9, 30)) == "2026-2027"
    assert valideaza_an("2026-2027") == 2026
    with pytest.raises(ValueError):
        valideaza_an("2026-2028")
    assert ani_de_urmarit(D(2027, 3, 1)) == ["2026-2027", "2027-2028"]
    assert ani_de_urmarit(D(2026, 11, 16)) == ["2026-2027"]
    assert stare_termen("2027-2028", D(2027, 9, 1), configurat=False).stare == "de_completat"
    assert stare_termen("2026-2027", D(2026, 11, 16), configurat=False).stare == "intarziat"
    assert stare_termen("2026-2027", D(2026, 11, 16), configurat=True).stare == "ok"
