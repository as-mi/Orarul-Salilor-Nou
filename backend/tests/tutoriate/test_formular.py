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


def _campanie_anterioara(client, db, campanie):
    """Campania de acum, trecută în `sesiune_incheiata`, cu un formular propriu; plus una nouă."""
    from .conftest import AN

    _adauga(client, campanie, text="Ce note ai?", obligatorie=True)
    _adauga(client, campanie, tip="single", text="Anul?", optiuni=["2", "3"])
    db.query(CampanieTutoriate).update({"stare": "sesiune_incheiata"})
    db.commit()
    noua = client.post(f"{URL}/campanii", json={"an_univ": AN, "semestru": 2}).json()["id"]
    return campanie, noua


def test_importa_formularul_campaniei_anterioare(client, db, campanie):
    """#55: întrebările se copiază (înlocuindu-le pe cele implicite) și rămân independente."""
    veche, noua = _campanie_anterioara(client, db, campanie)
    r = client.post(f"{URL}/campanie/{noua}/intrebari/import", json={"id_sursa": veche})
    assert r.status_code == 200, r.text
    copiate = r.json()["intrebari"]
    assert [(q["text"], q["tip"], q["obligatorie"], q["optiuni"], q["ordine"]) for q in copiate] == [
        ("Ce note ai?", "text", True, [], 1), ("Anul?", "single", False, ["2", "3"], 2),
    ]
    # o modificare în campania nouă nu atinge formularul celei vechi
    client.put(f"{URL}/intrebari/{copiate[0]['id']}", json={"tip": "text", "text": "Altceva?"})
    vechi = client.get(f"{URL}/campanie/{veche}/intrebari").json()["intrebari"]
    assert [q["text"] for q in vechi] == ["Ce note ai?", "Anul?"]


def test_importul_e_refuzat_din_aceeasi_campanie_sau_cand_exista_aplicatii(client, db, campanie):
    veche, noua = _campanie_anterioara(client, db, campanie)
    assert client.post(f"{URL}/campanie/{noua}/intrebari/import", json={"id_sursa": noua}).status_code == 422
    assert client.post(f"{URL}/campanie/{noua}/intrebari/import", json={"id_sursa": 999999}).status_code == 404
    # formularul campaniei încheiate nu se mai schimbă
    assert client.post(f"{URL}/campanie/{veche}/intrebari/import", json={"id_sursa": noua}).status_code == 422
    # după prima aplicație, importul ar lăsa răspunsurile fără întrebări
    from datetime import datetime

    from app.db.models import AplicatieTutoriat, User

    u = User(nume="Student", sso_sub="import-formular")
    db.add(u)
    db.flush()
    db.add(AplicatieTutoriat(id_campanie=noua, id_user=u.id, creat_la=datetime.now(), modificat_la=datetime.now()))
    db.commit()
    assert client.post(f"{URL}/campanie/{noua}/intrebari/import", json={"id_sursa": veche}).status_code == 422
