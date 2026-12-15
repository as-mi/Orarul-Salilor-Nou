"""„Orarul meu”: grupa salvată pe cont și propunerea de trecere în anul următor."""
from __future__ import annotations

from dataclasses import dataclass

import pytest
from sqlalchemy import func, select

from app.auth import COOKIE_NAME
from app.db.models import Grupa, Perioada, User
from app.domain.transfer import propune_transfer

VECHI, NOU = "2025-2026", "2026-2027"


# ---------------------------------------------------------------- propune_transfer (pur)

@dataclass
class G:
    nume: str
    specializare: str | None
    an_studiu: int | None


def test_transfer_pastreaza_ultimele_doua_cifre():
    candidate = [G("Grupa 241", "INFO", 2), G("Grupa 244", "INFO", 2), G("Grupa 344", "INFO", 3)]
    assert propune_transfer(G("Grupa 144", "INFO", 1), candidate).nume == "Grupa 244"


def test_transfer_master_nu_se_confunda_cu_licenta():
    # Grupa 201 și Master 501 sunt ambele MATE, anul 2, terminate în 01
    candidate = [G("Grupa 201", "MATE", 2), G("Master 501 (ASM)", "MATE", 2)]
    assert propune_transfer(G("Master 401 (ASM)", "MATE", 1), candidate).nume == "Master 501 (ASM)"
    assert propune_transfer(G("Grupa 101", "MATE", 1), candidate).nume == "Grupa 201"


def test_transfer_fara_raspuns_sigur():
    # an terminal: nu există anul 4 la MATE licență
    assert propune_transfer(G("Grupa 301", "MATE", 3), [G("Master 401 (ASM)", "MATE", 1)]) is None
    # cifrele nu se potrivesc și sunt mai multe variante
    assert propune_transfer(G("Grupa 145", "INFO", 1), [G("Grupa 241", "INFO", 2), G("Grupa 242", "INFO", 2)]) is None
    # cifrele nu se potrivesc, dar e o singură variantă
    assert propune_transfer(G("Grupa 145", "INFO", 1), [G("Grupa 241", "INFO", 2)]).nume == "Grupa 241"


# ---------------------------------------------------------------- API

def _grupa(db, nume, an, an_studiu, specializare="INFO", semigrupe=()):
    slug = nume.lower().replace(" ", "-")
    g = Grupa(nume=nume, an_universitar=an, tip="grupa", slug=slug, specializare=specializare, an_studiu=an_studiu)
    db.add(g)
    db.flush()
    for s in semigrupe:
        db.add(Grupa(nume=f"{nume} {s}", an_universitar=an, tip="semigrupa", slug=f"{slug}-{s.lower()}", parinte=g.id_grupa))
    return g


@pytest.fixture
def date(db):
    _grupa(db, "Grupa 144", VECHI, 1, semigrupe=("Gr_1", "Gr_2"))
    _grupa(db, "Grupa 344", VECHI, 3)
    _grupa(db, "Grupa 244", NOU, 2, semigrupe=("Gr_1",))
    _grupa(db, "Grupa 141", NOU, 1)
    db.add(Perioada(an_univ=VECHI, semestru=2))
    db.commit()
    return db


def _an_curent(db, an):
    for p in db.scalars(select(Perioada)):
        p.implicita = False
    db.flush()
    p = db.scalar(select(Perioada).where(Perioada.an_univ == an))
    if p is None:
        p = Perioada(an_univ=an, semestru=1)
        db.add(p)
    p.implicita = True
    db.commit()


@pytest.fixture
def student(client, cookie_student):
    client.cookies.set(COOKIE_NAME, cookie_student)
    return client


def test_fara_cont_401(client, date):
    client.cookies.clear()
    assert client.get("/api/eu/grupa").status_code == 401
    assert client.put("/api/eu/grupa", json={"slug": "grupa-144"}).status_code == 401


def test_alege_si_pastreaza_grupa(student, date):
    _an_curent(date, VECHI)
    gol = student.get("/api/eu/grupa").json()
    assert gol["grupa"] is None and gol["an_curent"] == VECHI

    r = student.put("/api/eu/grupa", json={"slug": "grupa-144", "semigrupa": "Gr_2"})
    assert r.status_code == 200
    r = student.get("/api/eu/grupa").json()
    assert r["grupa"]["slug"] == "grupa-144" and r["semigrupa"] == "Gr_2" and not r["invechita"]
    # un singur cont, oricâte cereri
    assert date.scalar(select(func.count()).select_from(User)) == 1

    assert student.put("/api/eu/grupa", json={"slug": "grupa-144", "semigrupa": "Gr_9"}).status_code == 422
    assert student.put("/api/eu/grupa", json={"slug": "grupa-244"}).status_code == 404  # alt an

    sters = student.put("/api/eu/grupa", json={"slug": None}).json()
    assert sters["grupa"] is None and sters["semigrupa"] is None


def test_an_nou_propune_grupa_urmatoare(student, date):
    _an_curent(date, VECHI)
    student.put("/api/eu/grupa", json={"slug": "grupa-144", "semigrupa": "Gr_1"})

    _an_curent(date, NOU)
    r = student.get("/api/eu/grupa").json()
    # grupa veche rămâne până confirmă studentul
    assert r["invechita"] and r["grupa"]["slug"] == "grupa-144" and r["an_curent"] == NOU
    assert r["propunere"] == {"slug": "grupa-244", "nume": "Grupa 244", "semigrupe": ["Gr_1"], "semigrupa": "Gr_1"}

    p = r["propunere"]
    confirmat = student.put("/api/eu/grupa", json={"slug": p["slug"], "semigrupa": p["semigrupa"]}).json()
    assert confirmat["grupa"]["slug"] == "grupa-244" and confirmat["semigrupa"] == "Gr_1"
    assert not confirmat["invechita"] and confirmat["propunere"] is None


def test_an_terminal_fara_propunere(student, date):
    _an_curent(date, VECHI)
    student.put("/api/eu/grupa", json={"slug": "grupa-344"})
    _an_curent(date, NOU)
    r = student.get("/api/eu/grupa").json()
    assert r["invechita"] and r["propunere"] is None
