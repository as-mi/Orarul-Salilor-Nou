"""Consensul pe toată citirea: aceeași materie se scrie la fel peste tot."""
from __future__ import annotations

from app.citire_web.consens import repara_romane, variante_canonice
from app.citire_web.nume import potriveste_tolerant


def test_romanele_amestecate():
    assert repara_romane("Algebra IlI") == "Algebra III"
    assert repara_romane("Algebra Il") == "Algebra II"
    # cuvintele obișnuite rămân
    assert repara_romane("LLMs&Cognition") == "LLMs&Cognition"
    assert repara_romane("Leustean L") == "Leustean L"


def test_contextul_bate_majoritatea():
    """`ApIWeb` e citit de 4 ori, `AplWeb` o dată, dar `Apl` apare și în alte materii."""
    valori = ["OptDezvApIWeb ASP.NET"] * 4 + ["OptDezvAplWeb ASP.NET", "OptDezvAplWeb Django", "OptDezvAplWeb GoLang"]
    assert variante_canonice(valori) == {"OptDezvApIWeb ASP.NET": "OptDezvAplWeb ASP.NET"}


def test_acronimul_ai_ramane():
    assert variante_canonice(["IngAlgorPtSistAl"] * 2 + ["IngAlgorPtSistAI"] * 2) == {
        "IngAlgorPtSistAl": "IngAlgorPtSistAI"
    }


def test_majusculele_nu_sunt_confuzii():
    assert variante_canonice(["UtilizareaSO"] * 6 + ["UtilizareasO"] * 2) == {}


def test_o_litera_gresita_in_nume():
    intregi = ["Floroiu Miruna", "Popa Ana", "Pope Ion"]
    assert potriveste_tolerant("Eloroiu M", intregi) == ["Floroiu Miruna"]
    assert potriveste_tolerant("Popa X", intregi) == []  # nume scurte: fără toleranță
    assert potriveste_tolerant("Eloroiu Z", intregi) == []  # inițiala nu se potrivește
