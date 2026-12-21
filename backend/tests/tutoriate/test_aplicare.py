"""#24: pagina de înscriere a tutorilor (`/api/tutoriate/aplica`)."""
from __future__ import annotations

import pytest

from app.db.models import AplicatieTutoriat, User

from .conftest import URL, ca, pozitie

APLICA = "/api/tutoriate/aplica"


@pytest.fixture
def recrutare(client, campanie, orar):
    """Campanie cu recrutarea deschisă: ProgAlgo și Analiza (INFO 1), o întrebare obligatorie."""
    p1 = pozitie(client, campanie, orar, "ProgAlgo")
    p2 = pozitie(client, campanie, orar, "Analiza")
    q = client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "text", "text": "De ce?", "obligatorie": True})
    client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "single", "text": "An?", "optiuni": ["2", "3"]})
    assert client.post(f"{URL}/campanie/{campanie}/stare", json={"stare": "recrutare_deschisa"}).status_code == 200
    intrebari = q.json()["intrebari"]
    return {"pozitii": (p1["id"], p2["id"]), "q": intrebari[0]["id"], "campanie": campanie}


def _student(client, db, fa_cookie, orar, grupa: str | None = "Grupa 231", sub="stud"):
    ca(client, fa_cookie(False, sub=sub))
    client.get("/api/me")
    u = db.query(User).filter_by(sso_sub=sub).one()
    u.id_grupa = orar.grupe[grupa].id_grupa if grupa else None
    db.commit()
    return u


def _corp(r, **v):
    return {"raspunsuri": {str(r["q"]): "Îmi place să explic."}, "materii": [{"id_pozitie": r["pozitii"][0]}],
            "disponibilitate": [{"zi": "Luni", "slot": 8, "stare": "nu_pot"}], **v}


def test_fara_cont_formularul_e_inchis_si_nu_se_poate_trimite(client, recrutare):
    client.cookies.clear()
    f = client.get(APLICA).json()
    assert (f["deschis"], f["motiv"]) == (False, "Conectează-te ca să aplici.")
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 401


def test_fara_grupa_formularul_nu_se_poate_trimite(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar, grupa=None)
    f = client.get(APLICA).json()
    assert f["deschis"] is False and "Orarul meu" in f["motiv"]
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 422


def test_formularul_are_intrebarile_pozitiile_si_orele_ocupate(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    f = client.get(APLICA).json()
    assert f["deschis"] and f["grupa"] == "Grupa 231"
    assert [q["text"] for q in f["intrebari"]] == ["De ce?", "An?"]
    assert {p["materie"] for p in f["pozitii"]} == {"ProgAlgo", "Analiza"}
    # BD, joi 14-16, la grupa 231
    assert f["ocupate"] == [{"zi": "Joi", "slot": 14, "stare": "nu_pot"}]
    assert f["sloturi"] == [8, 10, 12, 14, 16, 18]


def test_a_doua_trimitere_actualizeaza_aplicatia(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    a = client.post(APLICA, json=_corp(recrutare)).json()
    assert a["stare"] == "in_asteptare" and [m["materie"] for m in a["materii"]] == ["ProgAlgo"]
    b = client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": p} for p in recrutare["pozitii"]],
                                       disponibilitate=[])).json()
    assert b["id"] == a["id"]
    assert sorted(m["materie"] for m in b["materii"]) == ["Analiza", "ProgAlgo"]
    assert b["disponibilitate"] == []
    assert db.query(AplicatieTutoriat).count() == 1
    assert client.get(APLICA).json()["aplicatie"]["id"] == a["id"]


def test_raspunsurile_se_valideaza(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    assert client.post(APLICA, json=_corp(recrutare, raspunsuri={})).status_code == 422
    an = next(q for q in client.get(APLICA).json()["intrebari"] if q["text"] == "An?")["id"]
    raspunsuri = {str(recrutare["q"]): "da", str(an): "7"}
    assert client.post(APLICA, json=_corp(recrutare, raspunsuri=raspunsuri)).status_code == 422
    assert client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": 999}])).status_code == 422
    assert client.post(APLICA, json=_corp(recrutare, disponibilitate=[{"zi": "Luni", "slot": 9, "stare": "nu_pot"}])).status_code == 422


def test_dupa_recrutare_aplicatiile_sunt_refuzate(client, db, fa_cookie, orar, recrutare):
    client.post(f"{URL}/campanie/{recrutare['campanie']}/stare", json={"stare": "selectie_si_planificare"})
    _student(client, db, fa_cookie, orar)
    assert client.get(APLICA).json()["deschis"] is False
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 422
