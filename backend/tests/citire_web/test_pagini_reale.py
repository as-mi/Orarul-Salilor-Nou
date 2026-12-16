"""Pagini reale din prima citire de pe orar.bytenboards.games (semestrul 1, 2026-2027), citite
cap-coadă cu motorul OCR adevărat și **lexicon gol**, ca pe o bază nouă.

Durează câteva secunde (modelul ONNX); prinde exact regresia din producție: sala goală la toate
activitățile, lipită de profesor.
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("rapidocr_onnxruntime")

from app.citire_web.capacitati import citeste_capacitati
from app.citire_web.lexicon import Lexicon
from app.citire_web.ocr import RapidOCR, citeste_fisier

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(scope="module")
def motor():
    return RapidOCR()


def test_tabelul_salilor_de_pe_pagina_2(motor):
    sali = {c.nume: c.locuri for c in citeste_capacitati(FIXTURES / "tabel_sali_2026.png", motor)}
    assert len(sali) >= 30
    assert sali["Amf.501"] == 122 and sali["S.214"] == 70 and sali["L.410"] == 15
    assert sali["L.509"] == 30  # `L-509 (iOS)`: dotarea din paranteză nu e altă sală
    assert sali["L.414 Robotica"] is None  # sursa scrie `?`


def test_pagina_de_orar_nu_e_tabel_de_sali(motor):
    assert not [c for c in citeste_capacitati(FIXTURES / "pag_2026_grupa_133.png", motor) if c.locuri]


def test_grupa_133_pe_baza_goala(motor):
    p = citeste_fisier(FIXTURES / "pag_2026_grupa_133.png", motor, Lexicon())
    assert len(p.activitati) == 15
    assert all(a.sala for a in p.activitati), [a.ca_json() for a in p.activitati if not a.sala]
    # nicio sală rămasă lipită de profesor, nicio materie ruptă pe rânduri
    assert not [a.profesor for a in p.activitati if any(c.isdigit() for c in a.profesor)]
    materii = {a.materie for a in p.activitati}
    assert "Instr&TehBazaInfo" in materii and "StrAlgebriceInInfo" in materii
    assert ("Boriga R", "Amf.703") in {(a.profesor, a.sala) for a in p.activitati}
