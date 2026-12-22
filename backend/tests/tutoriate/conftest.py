"""Un orar mic pentru testele tutoriatelor: INFO anul 1 (seriile 13 și 14), INFO anul 2
(seria 23), MATE anul 1 (seria 10)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time

import pytest

from app.auth import COOKIE_NAME
from app.db.models import Grupa, Materie, Ora, Perioada

AN = "2026-2027"
URL = "/api/admin/tutoriate"


@dataclass
class Orar:
    perioada: Perioada
    grupe: dict[str, Grupa] = field(default_factory=dict)
    materii: dict[str, Materie] = field(default_factory=dict)


def _grupa(db, nume, tip, parinte=None, specializare="INFO", an_studiu=1, nr=None) -> Grupa:
    g = Grupa(nume=nume, an_universitar=AN, tip=tip, slug=nume.lower().replace(" ", "-"), specializare=specializare,
              an_studiu=an_studiu, parinte=parinte.id_grupa if parinte else None, nr_studenti=nr)
    db.add(g)
    db.flush()
    return g


def ora(db, o: Orar, grupa: str, materie: str, zi: str, de: int, pana: int) -> Ora:
    x = Ora(id_grupa=o.grupe[grupa].id_grupa, id_materie=o.materii[materie].id_materie, id_perioada=o.perioada.id_perioada,
            zi_saptamana=zi, ora_inceput=time(de), ora_sfarsit=time(pana))
    db.add(x)
    db.flush()
    return x


@pytest.fixture
def orar(db) -> Orar:
    p = Perioada(an_univ=AN, semestru=1, implicita=True)
    db.add(p)
    db.flush()
    o = Orar(perioada=p)
    info = _grupa(db, "INFO", "specializare", an_studiu=None)
    mate = _grupa(db, "MATE", "specializare", specializare="MATE", an_studiu=None)
    s13 = o.grupe["Seria 13"] = _grupa(db, "Seria 13", "serie", info)
    s14 = o.grupe["Seria 14"] = _grupa(db, "Seria 14", "serie", info)
    s23 = o.grupe["Seria 23"] = _grupa(db, "Seria 23", "serie", info, an_studiu=2)
    s10 = o.grupe["Seria 10"] = _grupa(db, "Seria 10", "serie", mate, specializare="MATE")
    o.grupe["Grupa 131"] = _grupa(db, "Grupa 131", "grupa", s13, nr=20)
    o.grupe["Grupa 132"] = _grupa(db, "Grupa 132", "grupa", s13, nr=30)
    o.grupe["Grupa 141"] = _grupa(db, "Grupa 141", "grupa", s14, nr=50)
    o.grupe["Grupa 231"] = _grupa(db, "Grupa 231", "grupa", s23, an_studiu=2, nr=25)
    o.grupe["Grupa 101"] = _grupa(db, "Grupa 101", "grupa", s10, specializare="MATE", nr=25)
    for nume in ("ProgAlgo", "Analiza", "BD", "Algebra"):
        m = o.materii[nume] = Materie(nume=nume, slug=nume.lower())
        db.add(m)
    db.flush()
    ora(db, o, "Seria 13", "ProgAlgo", "Luni", 8, 10)
    ora(db, o, "Grupa 141", "ProgAlgo", "Marti", 10, 12)
    ora(db, o, "Seria 13", "Analiza", "Miercuri", 12, 14)
    ora(db, o, "Grupa 231", "BD", "Joi", 14, 16)
    ora(db, o, "Grupa 101", "Algebra", "Vineri", 8, 10)
    db.commit()
    return o


@pytest.fixture
def campanie(client, orar) -> int:
    """Campanie nouă, cu formularul golit (testele își pun propriile întrebări; cele implicite
    sunt verificate în `test_formular.py`)."""
    r = client.post(f"{URL}/campanii", json={"an_univ": AN, "semestru": 1})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    for q in client.get(f"{URL}/campanie/{cid}/intrebari").json()["intrebari"]:
        client.delete(f"{URL}/intrebari/{q['id']}")
    return cid


def pozitie(client, campanie: int, o: Orar, materie: str, specializare="INFO", an_studiu=1, **v) -> dict:
    r = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": o.materii[materie].id_materie, "specializare": specializare, "an_studiu": an_studiu,
        "nr_tutoriate": 1, **v,
    })
    assert r.status_code == 200, r.text
    return r.json()


def ca(client, cookie: str):
    client.cookies.set(COOKIE_NAME, cookie)
    return client
