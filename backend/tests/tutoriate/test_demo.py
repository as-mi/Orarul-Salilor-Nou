"""Campania de test (`python -m app.tutoriate.demo`): pe orarul real al semestrului (aici, al
fixture-ului), doar anii 1–2, cu numărul de tutoriate al specializării, aplicații complete și o
planificare care se poate rula."""
from __future__ import annotations

import json
import random

import pytest
from sqlalchemy import select

from app.db.models import AplicatieMaterie, AplicatieTutoriat, Materie, PozitieTutoriat
from app.tutoriate import demo
from app.tutoriate.date import incarca_instanta
from app.tutoriate.planificare import planifica, tutoriate


def test_demo_foloseste_materiile_reale_si_se_poate_planifica(db, orar):
    r = random.Random(2026)
    c = demo.campania(db)
    n = demo.tutorii(db, c, r)
    db.commit()
    assert c.stare == "recrutare_deschisa" and n > 0
    pozitii = {db.get(Materie, p.id_materie).nume: p for p in
               db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))}
    # materiile din orar ale anilor 1–2; INFO cu 2 tutoriate, MATE cu 1
    assert set(pozitii) == {"ProgAlgo", "Analiza", "BD", "Algebra"}
    assert (pozitii["ProgAlgo"].nr_tutoriate, pozitii["Algebra"].nr_tutoriate) == (2, 1)
    aplicatii = list(db.scalars(select(AplicatieTutoriat)))
    assert all(a.telefon and a.email_contact and a.ore_practica is not None for a in aplicatii)
    assert any(json.loads(a.prieteni) for a in aplicatii)
    assert all(m.nota_obtinuta and m.tip_sala for m in db.scalars(select(AplicatieMaterie)))
    assert {"acceptat", "respins"} <= {a.stare for a in aplicatii} or len(aplicatii) < 7

    inst = incarca_instanta(db, c)
    cu_tutori = [p for p in inst.pozitii if p.tutori]
    assert {p.materie for p in cu_tutori} >= {"ProgAlgo", "Analiza"}  # tutorii din anul 2 de la INFO
    inst.pozitii = cu_tutori
    rez = planifica(inst, timp=30)
    assert len(tutoriate(rez.sedinte)) == sum(p.nr_tutoriate for p in cu_tutori), rez.mesaj


def test_materiile_fara_tutoriat_sunt_excluse():
    m = demo.MaterieDinOrar(1, "Educație fizică", "INFO", 1)
    assert not demo.cu_tutoriat(m) and not demo.cu_tutoriat(demo.MaterieDinOrar(2, "Algebră", "MATE", 3))
    assert demo.cu_tutoriat(demo.MaterieDinOrar(3, "Algebră", "MATE", 1))
    for nume in ("Psih Educ", "Pedagogie", "InfoAducereNivel", "OptDezvAplWeb Django", "Programare competitiva"):
        assert not demo.cu_tutoriat(demo.MaterieDinOrar(4, nume, "INFO", 1)), nume


def test_demo_refuza_a_doua_campanie_fara_reset(db, orar):
    demo.campania(db)
    db.commit()
    with pytest.raises(SystemExit):
        demo.campania(db)
    demo.reset(db)
    assert demo.campania(db).stare == "recrutare_deschisa"
