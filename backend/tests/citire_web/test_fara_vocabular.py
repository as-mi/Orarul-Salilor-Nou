"""Citirea pe o baza goala: fara vocabular, campurile se gasesc dupa forma si asezare.

In productie prima citire se face pe o baza goala, deci `Lexicon.din_baza` e gol. Aici sunt
cazurile reale din prima citire de pe orar.bytenboards.games, cu lexicon gol, plus formele
de sala si confuziile I/l si O/0 ale fontului.
"""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")

from app.citire_web.lexicon import Lexicon, imbina
from app.citire_web.ocr import ActivitateCitita, _scoate_forme
from app.citire_web.nume import repara_materie, repara_nume
from app.citire_web.sali import desparte_sala_din_coada, sala_dupa_forma

from .test_ocr import _citeste

GOL = Lexicon()


# --------------------------------------------------------------- sala dupa forma


@pytest.mark.parametrize(
    ("text", "sala"),
    [
        ("Amf.501", "Amf.501"),
        ("Amf. 501", "Amf.501"),
        ("L-509", "L.509"),
        ("L.410", "L.410"),
        ("S-415", "S.415"),
        ("S.211", "S.211"),
        ("L-414 Robotica", "L.414 Robotica"),
        ("L-509 (iOS)", "L.509"),
        ("IMAR (sala 414)", "IMAR 414"),
        ("ONLINE", "ONLINE"),
        ("Magurele, lab.", "Magurele, lab."),
        ("Fac.Fizica -Magurele", "Fac.Fizica -Magurele"),
        ("Amf.5O3", "Amf.503"),
        ("S-2l4", "S.214"),
    ],
)
def test_sala_recunoscuta_dupa_forma(text, sala):
    assert sala_dupa_forma(text) == sala


@pytest.mark.parametrize("text", ["Gr_1", "ProgAlgo", "Popescu S", "Lab", "lab.", "S.20", ""])
def test_ce_nu_e_sala(text):
    assert sala_dupa_forma(text) is None


def test_sala_din_coada():
    assert desparte_sala_din_coada("Boriga R Amf.703") == ("Boriga R", "Amf.703")
    assert desparte_sala_din_coada("Floroiu M L-414 Robotica") == ("Floroiu M", "L.414 Robotica")
    assert desparte_sala_din_coada("Tabusca S ONLINE") == ("Tabusca S", "ONLINE")
    assert desparte_sala_din_coada("Popescu S") == ("Popescu S", "")


def test_lexiconul_gol_accepta_sala_dupa_forma():
    p = GOL.sala("Amf.5O1")
    assert (p.valoare, p.din_vocabular) == ("Amf.501", True)
    assert not GOL.sala("ProgAlgo").din_vocabular


def test_vocabularul_tabelului_e_preferat():
    lex = imbina(GOL, Lexicon(sali=["L.414 Robotica"]))
    assert lex.sala("L-414 Robotica").valoare == "L.414 Robotica"


# --------------------------------------------------------------- confuziile fontului


@pytest.mark.parametrize(
    ("brut", "corect"),
    [
        ("lordache S", "Iordache S"),
        ("Alexe B / lonescu R", "Alexe B / Ionescu R"),
        ("Grigorescu Teodor-loan", "Grigorescu Teodor-Ioan"),
        ("Diaconescu Denisa / lova (Turlea) Ana", "Diaconescu Denisa / Iova (Turlea) Ana"),
        ("Kuvshynova 0", "Kuvshynova O"),
        # de neatins
        ("Leustean L", "Leustean L"),
        ("Ilie I", "Ilie I"),
        ("Iftimie S Magurele, lab.", "Iftimie S Magurele, lab."),
    ],
)
def test_repara_nume(brut, corect):
    assert repara_nume(brut) == corect


@pytest.mark.parametrize(
    ("brut", "corect"),
    [
        ("CalcNumlnfo", "CalcNumInfo"),
        ("StrAlgebricelnlnfo", "StrAlgebriceInInfo"),
        ("Co&ApllnVedArtif", "Co&AplInVedArtif"),
        ("CalcDifer&lntegr", "CalcDifer&Integr"),
        ("ArhMasinilntelig", "ArhMasiniIntelig"),
        # de neatins
        ("VulnerabSec", "VulnerabSec"),
        ("Calnic", "Calnic"),
        ("Blockchain", "Blockchain"),
    ],
)
def test_repara_materie(brut, corect):
    assert repara_materie(brut) == corect


# --------------------------------------------------------------- celule, lexicon gol


def test_sala_pe_randul_ei():
    act = _citeste(
        [(0, 20, "Dumitran M"), (0, 380, "Gr_1"), (1, 20, "LbForm&Autom (Lab, SI)"), (2, 370, "L-507")],
        GOL,
    )
    assert (act.profesor, act.materie, act.tip, act.sala) == ("Dumitran M", "LbForm&Autom", "Lab", "L.507")
    assert act.semigrupa == "Gr_1"


def test_sala_lipita_de_profesor():
    """Celula ingusta: decuparea lasa sala in acelasi grup cu profesorul."""
    act = _citeste([(0, 20, "Boriga R Amf.703"), (1, 20, "ProgAlgo (curs)")], GOL)
    assert (act.profesor, act.sala, act.materie) == ("Boriga R", "Amf.703", "ProgAlgo")


def test_materia_pe_doua_randuri_fara_vocabular():
    """`Instr&TehBaz` + `aInfo (curs)`: aSc a rupt cuvantul, se lipeste fara spatiu."""
    act = _citeste(
        [(0, 20, "Cheval H"), (1, 190, "Instr&TehBaz"), (2, 190, "aInfo (curs)"), (3, 370, "Amf.503")],
        GOL,
    )
    assert (act.profesor, act.materie, act.tip, act.sala) == (
        "Cheval H",
        "Instr&TehBazaInfo",
        "curs",
        "Amf.503",
    )


def test_paranteza_fara_deschidere():
    act = _citeste([(0, 20, "Floroiu M"), (1, 20, "IntroRobotica Lab)"), (2, 300, "L-414 Robotica")], GOL)
    assert (act.materie, act.tip) == ("IntroRobotica", "Lab")


def test_paranteza_fara_inchidere_lipita_de_semigrupa():
    act = _citeste([(0, 20, "Negru M"), (1, 20, "ProgAlgo (LabGr_1"), (2, 370, "L-506")], GOL)
    assert (act.materie, act.tip, act.semigrupa, act.sala) == ("ProgAlgo", "Lab", "Gr_1", "L.506")


def test_profesorul_cu_i_citit_l():
    act = _citeste([(0, 20, "lordache S"), (1, 20, "IntrReinfLearn (Lab)"), (2, 370, "L-202")], GOL)
    assert act.profesor == "Iordache S"


def test_materia_rupta_doar_dupa_asezare():
    """Grupul de deasupra, aliniat la stanga (profesorul de pe randul 2), nu e lipit la materie."""
    act = _citeste(
        [(0, 20, "Cheval H"), (1, 20, "Popescu A"), (2, 190, "ProgAlgo (curs)"), (3, 370, "Amf.503")],
        GOL,
    )
    assert act.materie == "ProgAlgo"


def test_text_obisnuit_pe_doua_randuri_cu_spatiu():
    """Pagina de conferinte: `SS - Algebra` + `comutativa` e o propozitie, nu o prescurtare."""
    act = _citeste(
        [(0, 20, "Vladoiu M"), (1, 190, "SS - Algebra"), (2, 190, "comutativa (seminar)"), (3, 370, "S.111")],
        GOL,
    )
    assert act.materie == "SS - Algebra comutativa"


def test_pe_baza_goala_nu_e_totul_nesigur():
    """Fără vocabular, un câmp găsit după structură, citit clar, nu mai cere verificare."""
    act = _citeste([(0, 20, "Boriga R"), (1, 20, "ProgAlgo (curs)"), (2, 370, "Amf.703")], GOL)
    assert act.nesigure == []


def test_pe_baza_goala_ramane_nesigur_ce_e_ciudat():
    act = _citeste([(0, 20, "Gherghe C YainMoheoPesy"), (1, 20, "Combinatorica (curs)")], GOL)
    assert "profesor" in act.nesigure
    # fără paranteza de tip, materia e ghicită doar după așezare
    act = _citeste([(0, 20, "Leustean L"), (1, 190, "SS - IA neurosimbolica"), (2, 370, "S.203")], GOL)
    assert "materie" in act.nesigure


# --------------------------------------------------------------- citirea #2 din producție


def test_sectiunea_optionalului_nu_e_profesor():
    """Pagina de opționale an 2 scrie diviziunea opționalului lângă profesor."""
    act = _citeste([(0, 20, "Benegui C sgr_11"), (1, 20, "OptDezvAplWeb ASP.NET (Lab)"), (2, 370, "L-508")], GOL)
    assert (act.profesor, act.sectiune, act.sala) == ("Benegui C", "sgr_11", "L.508")
    act = _citeste([(0, 20, "Voicu Pl seria_4"), (1, 20, "OptDezvAplWeb GoLang (curs)"), (2, 370, "Amf.501")], GOL)
    assert (act.profesor, act.sectiune) == ("Voicu Pl", "seria_4")


def test_titlul_ss_lipit_de_profesor_se_intoarce_la_materie():
    act = _citeste(
        [
            (0, 20, "Leustean L / Irofti P / Patrascu A sS - Logica, Optimizare si"),
            (1, 190, "Securitate"),
            (2, 370, "S.203"),
        ],
        GOL,
    )
    assert act.profesor == "Leustean L / Irofti P / Patrascu A"
    assert act.materie == "SS - Logica, Optimizare si Securitate"


def test_numele_intregi_din_titlurile_profesorilor_se_repara():
    assert repara_nume("Banu-Demergian lulia") == "Banu-Demergian Iulia"
    assert repara_nume("lonescu Costin-loan") == "Ionescu Costin-Ioan"
    assert repara_nume("Neagu Mario-lustin") == "Neagu Mario-Iustin"


def test_sala_din_tabel_corecteaza_lamurirea_cu_acelasi_numar():
    lex = Lexicon(sali=["L.414 Robotica", "Amf.503"])
    assert lex.sala("L.414 Robotia").valoare == "L.414 Robotica"
    assert lex.sala("Amf.508").valoare == "Amf.508"  # alt număr: altă sală, nu „corectăm”


# ------------------------------------------------------------------ din recenzia de cod


def test_fizica_singura_e_materie_nu_sala():
    assert sala_dupa_forma("Fizica") is None
    assert sala_dupa_forma("Fac.Fizica -Magurele")
    assert sala_dupa_forma("Fizica - Magurele")
    assert sala_dupa_forma("Amf.5i1") == "Amf.511"


def test_a_doua_varianta_de_materie_scoate_si_ea_sectiunea():
    act = ActivitateCitita(zi="Luni", ore="8-10", bbox=(0, 0, 1, 1), brut=[])
    assert _scoate_forme(act, "OptDezvAplWeb sgr_11", GOL) == "OptDezvAplWeb"
    assert _scoate_forme(act, "OptDezvApl Web sgr_11", GOL) == "OptDezvApl Web"
    assert act.sectiune == "sgr_11"


def test_sala_lipsa_din_tabelul_oficial_se_verifica():
    lex = Lexicon(sali=["Amf.503", "S.203"])
    act = _citeste([(0, 20, "Popescu A"), (1, 20, "Algebra (curs)"), (2, 370, "Amf.508")], lex)
    assert act.sala == "Amf.508" and "sala" in act.nesigure
    act = _citeste([(0, 20, "Popescu A"), (1, 20, "Algebra (curs)"), (2, 370, "Amf.503")], lex)
    assert "sala" not in act.nesigure
    # locurile din afară nu sunt în tabelul facultății, prin definiție
    act = _citeste([(0, 20, "Popescu A"), (1, 20, "Algebra (curs)"), (2, 370, "ONLINE")], lex)
    assert act.sala == "ONLINE" and "sala" not in act.nesigure
    # fără tabel (bază goală) nu avem cu ce compara: sala după formă e acceptată
    act = _citeste([(0, 20, "Popescu A"), (1, 20, "Algebra (curs)"), (2, 370, "Amf.508")], GOL)
    assert "sala" not in act.nesigure
