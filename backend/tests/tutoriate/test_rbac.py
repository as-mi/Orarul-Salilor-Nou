"""#19: responsabilul de tutoriate (permisiunea `tutoriate`) și tutorul (rândul din TUTOR)."""
from __future__ import annotations

from datetime import datetime, time

from app.auth import COOKIE_NAME
from app.db.models import Tutor, Tutoriat, User

ADMIN = "/api/admin/tutoriate/campanii"


def _tutoriat(db) -> Tutoriat:
    t = Tutoriat(an_univ="2026-2027", semestru=1, materie="ProgAlgo", zi_saptamana="Marti",
                 ora_inceput=time(14), ora_sfarsit=time(16), specializare="INFO", serii="13",
                 creat_la=datetime(2026, 10, 1))
    db.add(t)
    db.commit()
    return t


def _ca(client, cookie: str):
    client.cookies.set(COOKIE_NAME, cookie)
    return client


def test_fara_permisiune_nu_intra_in_tutoriate(client, fa_cookie):
    # are panou (altă permisiune), dar nu tutoriate
    _ca(client, fa_cookie(False, sub="ana", client=["structura"]))
    assert client.get(ADMIN).status_code == 403


def test_cu_permisiunea_tutoriate_intra(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="ana", client=["responsabil-tutoriate"]))
    assert client.get(ADMIN).status_code == 200
    assert "tutoriate" in client.get("/api/me").json()["permisiuni"]


def test_permisiunea_se_acorda_si_se_retrage_din_utilizatori(client, db, fa_cookie):
    _ca(client, fa_cookie(False, sub="ana"))
    client.get("/api/me")  # creează contul
    uid = db.query(User).filter_by(sso_sub="ana").one().id

    _ca(client, fa_cookie(True, sub="cddd"))
    assert client.put(f"/api/admin/utilizatori/{uid}/permisiuni", json={"chei": ["tutoriate"]}).status_code == 200
    _ca(client, fa_cookie(False, sub="ana"))
    assert client.get(ADMIN).status_code == 200

    _ca(client, fa_cookie(True, sub="cddd"))
    assert client.put(f"/api/admin/utilizatori/{uid}/permisiuni", json={"chei": []}).status_code == 200
    _ca(client, fa_cookie(False, sub="ana"))
    assert client.get(ADMIN).status_code == 403


def test_tutorul_modifica_doar_tutoriatele_lui(client, db, fa_cookie):
    al_lui, strain = _tutoriat(db), _tutoriat(db)
    _ca(client, fa_cookie(False, sub="tutor"))
    me = client.get("/api/me").json()
    assert me["tutoriate_tinute"] == []
    uid = db.query(User).filter_by(sso_sub="tutor").one().id
    db.add(Tutor(id_user=uid, id_tutoriat=al_lui.id_tutoriat))
    db.commit()

    assert client.get("/api/me").json()["tutoriate_tinute"] == [al_lui.id_tutoriat]
    assert client.put(f"/api/tutoriate/{al_lui.id_tutoriat}", json={}).status_code == 200
    assert client.put(f"/api/tutoriate/{strain.id_tutoriat}", json={}).status_code == 403
    assert client.post(f"/api/tutoriate/{strain.id_tutoriat}/anunturi", json={"text": "x"}).status_code == 403


def test_responsabilul_poate_modifica_orice_tutoriat(client, db, fa_cookie):
    t = _tutoriat(db)
    _ca(client, fa_cookie(False, sub="resp", client=["responsabil-tutoriate"]))
    assert client.put(f"/api/tutoriate/{t.id_tutoriat}", json={}).status_code == 200


def test_tutoriat_inexistent_e_404_si_anonimul_e_401(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="tutor"))
    assert client.put("/api/tutoriate/999", json={}).status_code == 404
    client.cookies.clear()
    assert client.put("/api/tutoriate/999", json={}).status_code == 401
