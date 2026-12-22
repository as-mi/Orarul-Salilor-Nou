"""Campania de test (`python -m app.tutoriate.demo`): orarul, campania, aplicațiile și o
planificare completă pe ele."""
from __future__ import annotations

import random

from sqlalchemy import select

from app.db.models import AplicatieTutoriat, PozitieTutoriat
from app.tutoriate import demo
from app.tutoriate.date import incarca_instanta
from app.tutoriate.planificare import planifica, tutoriate


def test_demo_creeaza_o_campanie_care_se_poate_planifica(db):
    r = random.Random(2026)
    demo.orarul(db, r)
    c = demo.campania(db)
    n = demo.tutorii(db, c, r)
    db.commit()
    assert c.stare == "recrutare_deschisa" and n == 31
    pozitii = list(db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie)))
    assert len(pozitii) == len(demo.POZITII)
    stari = [a.stare for a in db.scalars(select(AplicatieTutoriat))]
    assert stari.count("acceptat") >= 20 and "respins" in stari and "in_asteptare" in stari

    inst = incarca_instanta(db, c)
    assert all(p.tutori for p in inst.pozitii) and all(p.grupe for p in inst.pozitii)
    assert all(t.serie for t in inst.tutori.values())
    rez = planifica(inst, timp=30)
    assert len(tutoriate(rez.sedinte)) == sum(p.nr_tutoriate for p in inst.pozitii), rez.mesaj
    assert rez.fezabil, rez.mesaj


def test_demo_refuza_a_doua_campanie_fara_reset(db):
    r = random.Random(1)
    demo.orarul(db, r)
    demo.campania(db)
    db.commit()
    import pytest

    with pytest.raises(SystemExit):
        demo.campania(db)
    demo.reset(db)
    assert demo.campania(db).stare == "recrutare_deschisa"
