"""#21: Form Builder: întrebările formularului de înscriere."""
from __future__ import annotations

from app.db.models import CampanieTutoriate

from .conftest import URL


def _adauga(client, cid, **v):
    r = client.post(f"{URL}/campanie/{cid}/intrebari", json={"tip": "text", "text": "De ce?", **v})
    assert r.status_code == 200, r.text
    return r.json()


def test_adauga_modifica_si_sterge_intrebari(client, campanie):
    _adauga(client, campanie, obligatorie=True)
    r = _adauga(client, campanie, tip="multi", text="Ce limbaje știi?", optiuni=["C", " Python ", "C", ""])
    a, b = r["intrebari"]
    assert (a["ordine"], b["ordine"]) == (1, 2)
    assert b["optiuni"] == ["C", "Python"]
    r = client.put(f"{URL}/intrebari/{a['id']}", json={"tip": "single", "text": "An?", "optiuni": ["2", "3"]}).json()
    assert r["intrebari"][0]["tip"] == "single"
    r = client.delete(f"{URL}/intrebari/{a['id']}").json()
    assert [(q["text"], q["ordine"]) for q in r["intrebari"]] == [("Ce limbaje știi?", 1)]


def test_ordinea_se_salveaza_si_se_pastreaza(client, campanie):
    _adauga(client, campanie, text="unu")
    _adauga(client, campanie, text="doi")
    ids = [q["id"] for q in _adauga(client, campanie, text="trei")["intrebari"]]
    client.put(f"{URL}/campanie/{campanie}/intrebari/ordine", json={"ids": ids[::-1]})
    texte = [q["text"] for q in client.get(f"{URL}/campanie/{campanie}/intrebari").json()["intrebari"]]
    assert texte == ["trei", "doi", "unu"]
    assert client.put(f"{URL}/campanie/{campanie}/intrebari/ordine", json={"ids": ids[:2]}).status_code == 422


def test_intrebarea_cu_alegere_fara_optiuni_e_refuzata(client, campanie):
    r = client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "single", "text": "?", "optiuni": [" "]})
    assert r.status_code == 422


def test_formularul_nu_se_mai_editeaza_dupa_recrutare(client, db, campanie):
    q = _adauga(client, campanie)["intrebari"][0]
    db.query(CampanieTutoriate).update({"stare": "selectie_si_planificare"})
    db.commit()
    r = client.get(f"{URL}/campanie/{campanie}/intrebari").json()
    assert r["editabil"] is False
    assert client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "text", "text": "x"}).status_code == 422
    assert client.delete(f"{URL}/intrebari/{q['id']}").status_code == 422


def test_campania_noua_porneste_cu_motivatia_si_recomandarea(client, orar):
    from .conftest import AN

    cid = client.post(f"{URL}/campanii", json={"an_univ": AN, "semestru": 2}).json()["id"]
    intrebari = client.get(f"{URL}/campanie/{cid}/intrebari").json()["intrebari"]
    assert [q["text"].split(":")[0] for q in intrebari] == ["Motivație", "Recomandare"]
    assert all(q["obligatorie"] and q["tip"] == "text" for q in intrebari)
