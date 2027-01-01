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
    # limita incrementatorului din lista materiilor (#42)
    assert {m["specializare"]: m["max_tutoriate"] for m in materii} == {"INFO": 2, "MATE": 1}


def test_pozitia_primeste_implicit_toate_seriile(client, campanie, orar):
    p = pozitie(client, campanie, orar, "ProgAlgo")
    assert (p["serii"], p["nr_tutoriate"]) == (["13", "14"], 1)
    p = client.put(f"{URL}/pozitii/{p['id']}", json={"nr_tutoriate": 2}).json()
    assert (p["nr_tutoriate"], p["max_tutoriate"]) == (2, 2) and "prag" not in p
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


def test_limita_se_depaseste_doar_cu_motiv(client, campanie, orar):
    mate = client.post(f"{URL}/campanie/{campanie}/pozitii", json={
        "id_materie": orar.materii["Algebra"].id_materie, "specializare": "MATE", "an_studiu": 1,
    }).json()
    url = f"{URL}/pozitii/{mate['id']}"
    assert client.put(url, json={"nr_tutoriate": 3, "motiv_peste_limita": "   "}).status_code == 422
    r = client.put(url, json={"nr_tutoriate": 3, "motiv_peste_limita": " practica  la CTI 2 "}).json()
    assert (r["nr_tutoriate"], r["motiv_peste_limita"]) == (3, "practica la CTI 2")
    # motivul salvat rămâne la o nouă creștere; la revenirea sub limită dispare
    assert client.put(url, json={"nr_tutoriate": 4}).json()["motiv_peste_limita"] == "practica la CTI 2"
    assert client.put(url, json={"nr_tutoriate": 1}).json()["motiv_peste_limita"] is None


def test_tutoriate_doar_la_anii_1_2_si_la_cti_si_3():
    from app.domain.tutoriate import are_tutoriate, verifica_pozitia

    assert [are_tutoriate(a, "INFO") for a in (1, 2, 3, 4)] == [True, True, False, False]
    assert [are_tutoriate(a, "CTI") for a in (1, 2, 3, 4)] == [True, True, True, False]
    assert "anul 3 nu are tutoriate la INFO" in verifica_pozitia("INFO", 3, 1)
    assert verifica_pozitia("CTI", 3, 1) is None and "anul 4" in verifica_pozitia("CTI", 4, 1)
    assert verifica_pozitia("CTI", 2, 1) is None and "cel mult 1" in verifica_pozitia("CTI", 2, 2)
    assert verifica_pozitia("CTI", 2, 3, "practica") is None
    assert "la comun cu INFO" in verifica_pozitia("INFO-EN", 1, 1) and "cel mult 1" in verifica_pozitia("MATE-INFO", 2, 2)


def test_deschide_o_pozitie_la_toate_materiile_fara_sa_le_schimbe_pe_cele_deschise(client, campanie, orar):
    """#53: un singur buton deschide câte o poziție la fiecare materie care nu are încă una."""
    deja = pozitie(client, campanie, orar, "ProgAlgo", serii=["14"])
    deja = client.put(f"{URL}/pozitii/{deja['id']}", json={"nr_tutoriate": 2}).json()
    r = client.post(f"{URL}/campanie/{campanie}/pozitii/toate")
    assert r.status_code == 200, r.text
    assert r.json()["deschise"] == 3
    pozitii = {p["materie"]: p for p in r.json()["pozitii"]}
    assert set(pozitii) == {"ProgAlgo", "Analiza", "BD", "Algebra"}
    assert pozitii["ProgAlgo"] == deja
    assert (pozitii["Analiza"]["serii"], pozitii["Analiza"]["nr_tutoriate"]) == (["13"], 1)
    # a doua apăsare nu mai are ce deschide
    assert client.post(f"{URL}/campanie/{campanie}/pozitii/toate").json()["deschise"] == 0


def test_deschide_la_toate_doar_pana_la_publicare(client, campanie, orar, db):
    from app.db.models import CampanieTutoriate

    db.get(CampanieTutoriate, campanie).stare = "activ"
    db.commit()
    assert client.post(f"{URL}/campanie/{campanie}/pozitii/toate").status_code == 422
