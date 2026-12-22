"""#22: pozițiile deschise, alese din orarul semestrului campaniei."""
from __future__ import annotations

from .conftest import URL, pozitie


def test_materiile_vin_din_orarul_real_al_semestrului(client, campanie):
    materii = client.get(f"{URL}/campanie/{campanie}/materii").json()["materii"]
    vazute = {(m["materie"], m["specializare"], m["an_studiu"]): m["serii"] for m in materii}
    assert vazute == {
        ("ProgAlgo", "INFO", 1): ["13", "14"],
        ("Analiza", "INFO", 1): ["13"],
        ("BD", "INFO", 2): ["23"],
        ("Algebra", "MATE", 1): ["10"],
    }


def test_pozitia_primeste_implicit_toate_seriile_si_pragul_dupa_nr_tutoriate(client, campanie, orar):
    p = pozitie(client, campanie, orar, "ProgAlgo")
    assert (p["serii"], p["nr_tutoriate"], p["prag"]) == (["13", "14"], 1, 80)
    p = client.put(f"{URL}/pozitii/{p['id']}", json={"nr_tutoriate": 2}).json()
    assert p["prag"] == 90
    assert p["max_tutoriate"] == 2
    materii = client.get(f"{URL}/campanie/{campanie}/materii").json()["materii"]
    assert next(m for m in materii if m["materie"] == "ProgAlgo")["id_pozitie"] == p["id"]


def test_pozitia_duplicata_e_refuzata(client, campanie, orar):
    pozitie(client, campanie, orar, "ProgAlgo")
    r = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["ProgAlgo"].id_materie, "specializare": "INFO", "an_studiu": 1,
    })
    assert r.status_code == 409


def test_materia_din_afara_orarului_e_refuzata(client, campanie, orar):
    r = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["BD"].id_materie, "specializare": "INFO", "an_studiu": 1,
    })
    assert r.status_code == 422


def test_seriile_tinta_trebuie_sa_aiba_materia(client, campanie, orar):
    r = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["Analiza"].id_materie, "specializare": "INFO", "an_studiu": 1, "serii": ["14"],
    })
    assert r.status_code == 422
    p = pozitie(client, campanie, orar, "ProgAlgo", serii=["14"])
    assert p["serii"] == ["14"]


def test_coborarea_pragului_cere_motiv(client, campanie, orar):
    p = pozitie(client, campanie, orar, "ProgAlgo")
    url = f"{URL}/pozitii/{p['id']}"
    assert client.put(url, json={"prag_override": 70}).status_code == 422
    assert client.put(url, json={"prag_override": 85, "motiv_prag": "x"}).status_code == 422  # urcare
    p = client.put(url, json={"prag_override": 70, "motiv_prag": "Seria 14 are laboratoare seara"}).json()
    assert (p["prag"], p["motiv_prag"]) == (70, "Seria 14 are laboratoare seara")
    p = client.put(url, json={"prag_override": None}).json()
    assert (p["prag"], p["motiv_prag"]) == (80, None)


def test_pozitia_se_sterge(client, campanie, orar):
    p = pozitie(client, campanie, orar, "ProgAlgo")
    assert client.delete(f"{URL}/pozitii/{p['id']}").status_code == 200
    assert client.get(f"{URL}/campanie/{campanie}/pozitii").json()["pozitii"] == []


def test_info_are_cel_mult_doua_tutoriate_iar_mate_unul(client, campanie, orar):
    info = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["ProgAlgo"].id_materie, "specializare": "INFO", "an_studiu": 1,
    }).json()
    assert (info["nr_tutoriate"], info["max_tutoriate"]) == (2, 2)  # implicit: maximul specializării
    r = client.put(f"{URL}/pozitii/{info['id']}", json={"nr_tutoriate": 3})
    assert r.status_code == 422 and "cel mult 2 tutoriate" in r.json()["detail"]
    mate = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["Algebra"].id_materie, "specializare": "MATE", "an_studiu": 1,
    }).json()
    assert (mate["nr_tutoriate"], mate["max_tutoriate"]) == (1, 1)
    r = client.put(f"{URL}/pozitii/{mate['id']}", json={"nr_tutoriate": 2})
    assert r.status_code == 422 and "cel mult 1 tutoriat" in r.json()["detail"]


def test_tutoriate_doar_la_anii_1_2_si_la_cti_si_3():
    from app.domain.tutoriate import are_tutoriate, verifica_pozitia

    assert [are_tutoriate(a, "INFO") for a in (1, 2, 3, 4)] == [True, True, False, False]
    assert [are_tutoriate(a, "CTI") for a in (1, 2, 3, 4)] == [True, True, True, False]
    assert "anul 3 nu are tutoriate la INFO" in verifica_pozitia("INFO", 3, 1)
    assert verifica_pozitia("CTI", 3, 1) is None and "anul 4" in verifica_pozitia("CTI", 4, 1)
    assert verifica_pozitia("CTI", 2, 1) is None and "cel mult 1" in verifica_pozitia("CTI", 2, 2)
    assert verifica_pozitia("INFO-EN", 1, 2) is None and "cel mult 1" in verifica_pozitia("MATE-INFO", 2, 2)
