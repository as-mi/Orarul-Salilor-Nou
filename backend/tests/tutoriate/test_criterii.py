"""Criteriile de selecție: ordonarea candidaților unei materii, ordinea aleasă pe campanie,
punctajul pentru motivație și recomandare și preferința planificării pentru primii clasați."""
from __future__ import annotations

import pytest

from app.domain.criterii import IMPLICITE, Candidat, din_json, ordoneaza, valideaza
from app.tutoriate.planificare import Pozitie, Tutor, planifica

from .conftest import URL, ca
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401
from .test_planificare import _inst


def _c(i, nota=9.0, ore=10, nr=1, punctaj=None):
    return Candidat(i, nota, ore, nr, punctaj)


def test_nota_apoi_orele_apoi_materiile_apoi_motivatia():
    lista = [_c(1, 9, 10, 1, 8), _c(2, 10, 0, 3, 5), _c(3, 9, 40, 2, 9), _c(4, 9, 40, 1, 2)]
    assert [c.id_aplicatie for c in ordoneaza(lista, IMPLICITE)] == [2, 4, 3, 1]


def test_la_egalitate_cine_vrea_mai_multe_materii_nu_are_prioritate():
    lista = [_c(1, nr=3), _c(2, nr=1)]
    assert [c.id_aplicatie for c in ordoneaza(lista, IMPLICITE)] == [2, 1]


def test_ordinea_criteriilor_schimba_clasamentul():
    lista = [_c(1, nota=10, punctaj=3), _c(2, nota=8, punctaj=9)]
    ordine = ("motivatie", "nota", "ore_practica", "nr_materii")
    assert [c.id_aplicatie for c in ordoneaza(lista, ordine)] == [2, 1]


def test_ce_lipseste_vine_la_urma():
    lista = [_c(1, punctaj=None), _c(2, punctaj=4)]
    assert [c.id_aplicatie for c in ordoneaza(lista, ("motivatie", "nota", "ore_practica", "nr_materii"))] == [2, 1]


def test_ordinea_salvata_trebuie_sa_contina_fiecare_criteriu_o_data():
    with pytest.raises(ValueError):
        valideaza(["nota", "nota", "ore_practica", "motivatie"])
    assert din_json(None) == IMPLICITE and din_json('["x"]') == IMPLICITE


def test_planificarea_il_prefera_pe_primul_clasat():
    tutori = [Tutor(1, "Al doilea"), Tutor(2, "Primul")]
    p = Pozitie(1, "ProgAlgo", 1, (1, 2), ordine=(2, 1))
    r = planifica(_inst([p], tutori, max_tutori=1), timp=10)
    assert [s.id_tutor for s in r.sedinte] == [2]


def _aplica(client, db, fa_cookie, orar, r, sub, nota, ore):
    _student(client, db, fa_cookie, orar, sub=sub)
    corp = _corp(r, materii=[{"id_pozitie": r["pozitii"][0], "nota": nota}], ore_practica=ore)
    return client.post(APLICA, json=corp).json()["id"]


def test_candidatii_materiei_ordonati_si_punctajul(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    a = _aplica(client, db, fa_cookie, orar, recrutare, "a", 9, 10)
    b = _aplica(client, db, fa_cookie, orar, recrutare, "b", 9, 10)
    c = _aplica(client, db, fa_cookie, orar, recrutare, "c", 10, 0)
    ca(client, fa_cookie(True, sub="admin"))
    url = f"{URL}/pozitii/{recrutare['pozitii'][0]}/candidati"
    d = client.get(url).json()
    assert [x["cheie"] for x in d["criterii"]] == list(IMPLICITE)
    assert [x["id_aplicatie"] for x in d["candidati"]] == [c, a, b] and d["candidati"][0]["rang"] == 1
    # orele de practică rămase, lângă maximul grupei candidatului (#57): INFO, anul 2 → 160
    assert [(x["ore_practica"], x["ore_practica_maxime"]) for x in d["candidati"]] == [(0, 160), (10, 160), (10, 160)]
    ca(client, fa_cookie(True, sub="admin"))
    assert client.get(f"{URL}/aplicatii/{a}").json()["ore_practica_maxime"] == 160
    # b primește punctaj la motivație; cu motivația pe primul loc, b urcă
    assert client.put(f"{URL}/aplicatii/{b}/punctaj", json={"punctaj": 9}).json() == {"punctaj": 9}
    assert client.put(f"{URL}/aplicatii/{b}/punctaj", json={"punctaj": 11}).status_code == 422
    cid = recrutare["campanie"]
    r = client.put(f"{URL}/campanie/{cid}/criterii", json={"criterii": ["motivatie", "nota", "ore_practica", "nr_materii"]})
    assert r.status_code == 200 and r.json()["criterii"][0]["cheie"] == "motivatie"
    assert [x["id_aplicatie"] for x in client.get(url).json()["candidati"]] == [b, c, a]
    assert client.get(f"{URL}/aplicatii/{b}").json()["punctaj"] == 9
    assert client.put(f"{URL}/campanie/{cid}/criterii", json={"criterii": ["nota"]}).status_code == 422


def test_candidatul_isi_arata_toate_materiile_cu_nota_si_profesorul(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    """#62: „Extinde” la candidat: materiile alese, cu nota, profesorul, sala și starea la fiecare."""
    p1, p2 = recrutare["pozitii"]
    _student(client, db, fa_cookie, orar, sub="x")
    corp = _corp(recrutare, materii=[
        {"id_pozitie": p1, "nota": 9.5, "profesor": "Ionescu A"},
        {"id_pozitie": p2, "nota": 8, "profesor": "Marin B", "tip_sala": "laborator"},
    ])
    a = client.post(APLICA, json=corp).json()["id"]
    ca(client, fa_cookie(True, sub="admin"))
    assert client.put(f"{URL}/aplicatii/{a}", json={"stare": "acceptat"}).status_code == 200
    assert client.put(f"{URL}/aplicatii/{a}/materii/{p2}", json={"decizie": "respins"}).status_code == 200
    c = client.get(f"{URL}/pozitii/{p1}/candidati").json()["candidati"][0]
    assert [(m["materie"], m["nota"], m["profesor"], m["tip_sala"], m["stare"]) for m in c["materii"]] == [
        ("Analiza", 8, "Marin B", "laborator", "respins"),
        ("ProgAlgo", 9.5, "Ionescu A", "seminar", "acceptat"),
    ]
    assert c["nr_materii"] == 2
