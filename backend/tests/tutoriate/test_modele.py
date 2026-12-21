"""#17: modelele campaniei de tutoriate: CHECK-urile pe stări și unicitățile."""
from __future__ import annotations

from datetime import datetime, time

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    AplicatieDisponibilitate, AplicatieTutoriat, CampanieTutoriate, Materie, PozitieTutoriat, Tutoriat, User,
)

ACUM = datetime(2026, 10, 1, 12, 0)


def _campanie(db, **v) -> CampanieTutoriate:
    c = CampanieTutoriate(an_univ="2026-2027", semestru=1, creat_de="Ana", creat_la=ACUM, **v)
    db.add(c)
    db.flush()
    return c


def _user(db, sub="u1") -> User:
    u = User(nume="Student", sso_sub=sub)
    db.add(u)
    db.flush()
    return u


def _aplicatie(db, c, u) -> AplicatieTutoriat:
    a = AplicatieTutoriat(id_campanie=c.id_campanie, id_user=u.id, creat_la=ACUM, modificat_la=ACUM)
    db.add(a)
    db.flush()
    return a


def test_campania_porneste_in_draft_cu_pragurile_implicite(db):
    c = _campanie(db)
    db.commit()
    assert (c.stare, c.prag_1, c.prag_2, c.prag_3) == ("draft", 80, 90, 95)


def test_starea_campaniei_e_din_vocabular(db):
    with pytest.raises(IntegrityError):
        _campanie(db, stare="inventata")


def test_o_singura_aplicatie_pe_user_si_campanie(db):
    c, u = _campanie(db), _user(db)
    _aplicatie(db, c, u)
    with pytest.raises(IntegrityError):
        _aplicatie(db, c, u)


def test_o_disponibilitate_pe_aplicatie_zi_si_slot(db):
    a = _aplicatie(db, _campanie(db), _user(db))
    db.add(AplicatieDisponibilitate(id_aplicatie=a.id_aplicatie, zi="Luni", slot=8, stare="nu_pot"))
    db.flush()
    db.add(AplicatieDisponibilitate(id_aplicatie=a.id_aplicatie, zi="Luni", slot=8, stare="nu_prefer"))
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize("camp", [{"zi": "Sambata"}, {"slot": 9}, {"stare": "poate"}])
def test_disponibilitatea_refuza_valori_din_afara_grilei(db, camp):
    a = _aplicatie(db, _campanie(db), _user(db))
    db.add(AplicatieDisponibilitate(id_aplicatie=a.id_aplicatie, **{"zi": "Luni", "slot": 8, "stare": "nu_pot", **camp}))
    with pytest.raises(IntegrityError):
        db.flush()


def test_pragul_coborat_cere_motiv(db):
    c = _campanie(db)
    m = Materie(nume="ProgAlgo", slug="progalgo")
    db.add(m)
    db.flush()
    db.add(PozitieTutoriat(id_campanie=c.id_campanie, id_materie=m.id_materie, specializare="INFO", an_studiu=1,
                           serii="13,14", prag_override=70))
    with pytest.raises(IntegrityError):
        db.flush()


def test_pozitia_duplicata_e_refuzata(db):
    c = _campanie(db)
    m = Materie(nume="ProgAlgo", slug="progalgo")
    db.add(m)
    db.flush()
    for _ in range(2):
        db.add(PozitieTutoriat(id_campanie=c.id_campanie, id_materie=m.id_materie, specializare="INFO",
                               an_studiu=1, serii="13"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_tutoriatele_din_ocr_au_coloanele_noi_goale(db):
    t = Tutoriat(an_univ="2026-2027", semestru=1, materie="Analiza", zi_saptamana="Luni",
                 ora_inceput=time(8), ora_sfarsit=time(10), specializare="INFO", serii="13", creat_la=ACUM)
    db.add(t)
    db.commit()
    assert (t.id_campanie, t.id_pozitie, t.link_whatsapp, t.link_github, t.descriere) == (None,) * 5
