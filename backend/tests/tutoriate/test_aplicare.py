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
    """O aplicație completă; fiecare materie primește nota și sala, dacă testul nu le dă."""
    materii = [{"nota": 9, "tip_sala": "seminar", "profesor": "Popescu M", **m}
               for m in v.pop("materii", [{"id_pozitie": r["pozitii"][0]}])]
    return {"raspunsuri": {str(r["q"]): "Îmi place să explic."}, "materii": materii,
            "disponibilitate": [{"zi": "Luni", "slot": 8, "stare": "nu_pot"}],
            "telefon": "0722 123 456", "email_contact": "tutor@s.unibuc.ro", "ore_practica": 20, **v}


def test_fara_cont_formularul_e_inchis_si_nu_se_poate_trimite(client, recrutare):
    client.cookies.clear()
    f = client.get(APLICA).json()
    assert (f["deschis"], f["motiv"]) == (False, "Conectează-te ca să aplici.")
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 401


def test_fara_grupa_formularul_cere_grupa(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar, grupa=None)
    f = client.get(APLICA).json()
    assert f["deschis"] and f["motiv_grupa"] == "Alege-ți grupa." and f["pozitii"] == [] and f["grupe"]
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 422


def test_formularul_are_intrebarile_pozitiile_si_orele_ocupate(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    f = client.get(APLICA).json()
    assert f["deschis"] and f["grupa"] == "Grupa 231"
    assert [q["text"] for q in f["intrebari"]] == ["De ce?", "An?"]
    assert {p["materie"] for p in f["pozitii"]} == {"ProgAlgo", "Analiza"}
    # BD, joi 14-16, la grupa 231: orele 14–15 și 15–16 (grila e din oră în oră, #46)
    assert f["ocupate"] == [{"zi": "Joi", "slot": 14, "stare": "nu_pot"}, {"zi": "Joi", "slot": 15, "stare": "nu_pot"}]
    assert f["sloturi"] == list(range(8, 21))
    assert f["ore_practica_maxime"] == 160  # INFO, anul 2
    # „Vezi orarul meu” (#47): orarul propriu, cu numele materiilor
    assert [(a["zi"], a["inceput"], a["materie"]) for a in f["orar"]] == [("Joi", "14:00", "BD")]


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
    assert client.post(APLICA, json=_corp(recrutare, disponibilitate=[{"zi": "Luni", "slot": 21, "stare": "nu_pot"}])).status_code == 422


def test_dupa_recrutare_aplicatiile_sunt_refuzate(client, db, fa_cookie, orar, recrutare):
    client.post(f"{URL}/campanie/{recrutare['campanie']}/stare", json={"stare": "selectie_si_planificare"})
    _student(client, db, fa_cookie, orar)
    assert client.get(APLICA).json()["deschis"] is False
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 422


def test_nota_sala_contactul_orele_si_prietenii_se_salveaza(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    corp = _corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "nota": 9.5, "tip_sala": "laborator"}],
                 prieteni=[" Prieten@Unibuc.ro ", "tutor@s.unibuc.ro"])
    a = client.post(APLICA, json=corp)
    assert a.status_code == 200, a.text
    a = a.json()
    assert (a["materii"][0]["nota_obtinuta"], a["materii"][0]["tip_sala"]) == (9.5, "laborator")
    assert (a["telefon"], a["email_contact"], a["ore_practica"]) == ("0722 123 456", "tutor@s.unibuc.ro", 20)
    # fără spații, cu litere mici, fără emailul propriu
    assert a["prieteni"] == ["prieten@unibuc.ro"]
    assert client.get(APLICA).json()["aplicatie"]["prieteni"] == ["prieten@unibuc.ro"]
    a = client.post(APLICA, json=_corp(recrutare, prieteni=["a@unibuc.ro", "A@Unibuc.ro"])).json()
    assert a["prieteni"] == ["a@unibuc.ro"]  # fără dubluri


def test_campurile_noi_sunt_obligatorii_si_validate(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    p = recrutare["pozitii"][0]
    for gresit in (
        {"materii": [{"id_pozitie": p, "tip_sala": "seminar"}]},  # fără notă
        {"materii": [{"id_pozitie": p, "nota": 11, "tip_sala": "seminar"}]},
        {"materii": [{"id_pozitie": p, "nota": 9, "tip_sala": "amfiteatru"}]},
        {"telefon": "abc"},
        {"telefon": "6767676767"},  # #48: fără prefix valid
        {"telefon": "0722 123"},
        {"email_contact": "nu-e-email"},
        {"email_contact": "tutor@gmail.com"},  # doar @s.unibuc.ro
        {"ore_practica": -1},
        {"ore_practica": 700},
        {"ore_practica": 161},  # Grupa 231 e INFO, anul 2: cel mult 160
        {"prieteni": ["a@b.ro", "c@d.ro", "e@f.ro"]},
    ):
        corp = _corp(recrutare)
        corp.update(gresit)
        assert client.post(APLICA, json=corp).status_code == 422, gresit
    corp = _corp(recrutare)
    del corp["telefon"]
    assert client.post(APLICA, json=corp).status_code == 422
    # emailul instituțional e opțional; telefoanele străine și cu prefix trec
    for bun in ({"email_contact": None}, {"telefon": "+40 722-123-456"}, {"telefon": "+33 6 12 34 56 78"},
                {"telefon": "021 312 3456"}):
        assert client.post(APLICA, json=_corp(recrutare, **bun)).status_code == 200, bun
    assert client.post(APLICA, json=_corp(recrutare, prieteni=["nu un email"])).status_code == 422


def test_grupa_se_alege_in_formular_si_conteaza_la_eligibilitate(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar, grupa="Grupa 131")  # în „Orarul meu”: anul 1, nimic eligibil
    f = client.get(APLICA).json()
    # anul 1 află de la început că nu poate aplica (#49), nu abia la trimitere
    assert f["pozitii"] == [] and "anul 1" in f["motiv_grupa"]
    g231 = orar.grupe["Grupa 231"].id_grupa
    f = client.get(APLICA, params={"id_grupa": g231}).json()
    assert f["id_grupa"] == g231 and {p["materie"] for p in f["pozitii"]} == {"ProgAlgo", "Analiza"}
    a = client.post(APLICA, json={**_corp(recrutare), "id_grupa": g231})
    assert a.status_code == 200, a.text
    assert db.get(AplicatieTutoriat, a.json()["id"]).id_grupa == g231
    assert client.get(APLICA).json()["id_grupa"] == g231  # aplicația trimisă păstrează grupa aleasă


def test_profesorul_e_cerut_si_propus_din_orar(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    corp = _corp(recrutare)
    corp["materii"][0].pop("profesor")
    assert client.post(APLICA, json=corp).status_code == 422
    a = client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "profesor": "  Ionescu   A "}]))
    assert a.json()["materii"][0]["profesor"] == "Ionescu A"


def test_nota_in_afara_intervalului_are_mesaj_clar(client, db, fa_cookie, orar, recrutare):
    _student(client, db, fa_cookie, orar)
    r = client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "nota": 11}]))
    assert r.status_code == 422 and "nota trebuie să fie între 1 și 10" in r.text


def test_sala_poate_fi_nu_conteaza(client, db, fa_cookie, orar, recrutare):
    """#59: „Nu contează” (oricare) se salvează și, la planificare, nu cere laborator."""
    from app.db.models import AplicatieMaterie, AplicatieTutoriat
    from app.tutoriate.date import candidati

    _student(client, db, fa_cookie, orar)
    p = recrutare["pozitii"][0]
    corp = _corp(recrutare, materii=[{"id_pozitie": p, "nota": 9, "tip_sala": "oricare"}])
    a = client.post(APLICA, json=corp)
    assert a.status_code == 200, a.text
    assert a.json()["materii"][0]["tip_sala"] == "oricare"
    db.query(AplicatieTutoriat).update({"stare": "acceptat"})
    db.query(AplicatieMaterie).update({"eligibil": True})
    db.commit()
    cand, _obligatorii, _aplicatii, laborator = candidati(db, recrutare["campanie"])
    assert len(cand[p]) == 1 and not laborator.get(p)
