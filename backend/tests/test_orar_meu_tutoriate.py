"""#38: tutoriatele în „Orarul meu” — cele ținute apar automat (și fără grupă), cele alese de
student din pagina publică; ambele ajung în exportul în calendar."""
from __future__ import annotations

from datetime import datetime, time

from app.auth import COOKIE_NAME
from app.db.models import Tutor, Tutoriat, User

from .test_export import _evenimente, _materie, _structura
from .test_orar_meu import ana  # noqa: F401
from .test_orar_public import _incarca


def _tutoriat(db, materie: str, serii: str) -> Tutoriat:
    t = Tutoriat(an_univ="2026-2027", semestru=1, materie=materie, zi_saptamana="Joi", ora_inceput=time(18),
                 ora_sfarsit=time(20), specializare="INFO", serii=serii, creat_la=datetime.now())
    db.add(t)
    db.commit()
    return t


def _tine(db, sub: str, t: Tutoriat) -> None:
    u = db.query(User).filter_by(sso_sub=sub).one()
    db.add(Tutor(id_user=u.id, id_tutoriat=t.id_tutoriat))
    db.commit()


def test_tutorul_isi_vede_tutoriatele_tinute_fara_abonare(ana, db):  # noqa: F811
    t = _tutoriat(db, "Tutoriat ținut", "34")  # alt an decât grupa ei: nu e pe orarul grupei
    _tine(db, "ana", t)
    orar = ana.get("/api/eu/orar").json()
    tinute = [a for a in orar["activitati"] if a.get("tinut")]
    assert [a["materie"] for a in tinute] == ["Tutoriat ținut"]
    _structura(db)
    ev = _evenimente(ana.post("/api/export/calendar", json={"context": "meu"}).text)
    assert _materie(ev, "Tutoriat ținut")


def test_un_tutor_fara_grupa_isi_vede_totusi_tutoriatele(client, db, fa_cookie):
    _incarca(client)
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="tutor", email="t@asmi.ro"))
    client.get("/api/me")
    assert client.get("/api/eu/orar").json() == {"grupa": None}
    _tine(db, "tutor", _tutoriat(db, "Tutoriat ținut", "34"))
    orar = client.get("/api/eu/orar").json()
    assert orar["grupa"] is None and [a["materie"] for a in orar["activitati"]] == ["Tutoriat ținut"]
    _structura(db)
    r = client.post("/api/export/calendar", json={"context": "meu"})
    assert r.status_code == 200 and _materie(_evenimente(r.text), "Tutoriat ținut")


def test_studentul_se_aboneaza_din_pagina_publica(ana, db):  # noqa: F811
    _tutoriat(db, "Tutoriat ales", "14")
    cheie = ana.get("/api/tutoriate/campanie").json()["tutoriate"][0]["cheie"]
    assert ana.put("/api/eu/orar/tutoriate", json={"cheie": cheie, "ales": True}).json() == {"tutoriate_alese": [cheie]}
    assert ana.get("/api/tutoriate/campanie").json()["alese"] == [cheie]
    orar = ana.get("/api/eu/orar").json()
    assert cheie in orar["tutoriate_alese"]
    _structura(db)
    ev = _evenimente(ana.post("/api/export/calendar", json={"context": "meu"}).text)
    assert _materie(ev, "Tutoriat ales")
    ana.put("/api/eu/orar/tutoriate", json={"cheie": cheie, "ales": False})
    assert not _materie(_evenimente(ana.post("/api/export/calendar", json={"context": "meu"}).text), "Tutoriat ales")
