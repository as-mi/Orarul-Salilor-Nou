"""Cine poate ține tutoriat la ce: anii strict mai mici, aceeași specializare, fără master;
INFO anii 2–3 și la INFO-EN, în engleză, cu certificat B2+. Formularul arată doar ce e eligibil."""
from __future__ import annotations

import pytest

from app.db.models import AplicatieTutoriat, Materie, OraGrupa
from app.domain.tutoriate import domeniu, e_master, eligibilitate, intreaba_engleza

from .conftest import URL, _grupa, ora, pozitie
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401

CERT = f"{APLICA}/certificat"
PDF = b"%PDF-1.4\n% certificat B2\n%%EOF\n"


@pytest.mark.parametrize("an,spec,an_p,spec_p,ok,motiv", [
    (2, "INFO", 1, "INFO", True, None),
    (3, "INFO", 2, "INFO", True, None),
    (4, "CTI", 3, "CTI", True, None),
    (2, "INFO", 2, "INFO", False, "Ești în anul 2; materia e în anul 2."),
    (1, "INFO", 1, "INFO", False, "Ești în anul 1; materia e în anul 1."),
    (2, "MATE", 1, "INFO", False, "Ești la MATE; materia e la INFO."),
    (2, "INFO-EN", 1, "INFO", True, None),
    (2, "CTI", 1, "INFO", False, "Ești la CTI; materia e la INFO."),
    (None, "INFO", 1, "INFO", False, "Grupa ta nu are anul sau specializarea cunoscute."),
    (2, None, 1, "INFO", False, "Grupa ta nu are anul sau specializarea cunoscute."),
])
def test_regula_de_eligibilitate(an, spec, an_p, spec_p, ok, motiv):
    assert eligibilitate(an, spec, an_p, spec_p) == (ok, motiv)


def test_masterul_nu_tine_tutoriate():
    assert e_master("Master 412 (NLP - Natural Language Processing)") and not e_master("Grupa 231")
    assert eligibilitate(2, "INFO", 1, "INFO", master=True) == (False, "Studenții de la master nu pot ține tutoriate.")


def test_info_en_e_la_comun_cu_info_si_engleza_se_intreaba_la_info_2_3():
    assert domeniu("INFO-EN") == "INFO" and domeniu("CTI") == "CTI"
    assert [intreaba_engleza("INFO", a) for a in (1, 2, 3, 4)] == [False, True, True, False]
    assert not intreaba_engleza("CTI", 2)


def test_formularul_arata_doar_materiile_eligibile(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 131")
    assert client.get(APLICA).json()["pozitii"] == []
    _student(client, db, fa_cookie, orar, grupa="Grupa 231", sub="al-doilea")
    assert {p["materie"] for p in client.get(APLICA).json()["pozitii"]} == {"ProgAlgo", "Analiza"}


def test_serverul_refuza_materia_neeligibila(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")  # INFO anul 2
    corp = _corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "justificare_derogare": "Am 10."}])
    # grupa din formular: MATE anul 2 nu poate ține la INFO
    orar.grupe["Grupa 201"] = _grupa(db, "Grupa 201", "grupa", orar.grupe["Seria 10"], specializare="MATE", an_studiu=2)
    db.commit()
    r = client.post(APLICA, json={**corp, "id_grupa": orar.grupe["Grupa 201"].id_grupa})
    assert r.status_code == 422, r.text


def test_masterandul_nu_poate_aplica(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    orar.grupe["Master 512"] = _grupa(db, "Master 512 (NLP)", "grupa", orar.grupe["Seria 23"], an_studiu=2)
    db.commit()
    _student(client, db, fa_cookie, orar, grupa="Master 512")
    f = client.get(APLICA).json()
    assert f["motiv_grupa"] == "Studenții de la master nu pot ține tutoriate." and f["pozitii"] == []
    assert "Master 512 (NLP)" not in {g["nume"] for g in f["grupe"]}
    assert client.post(APLICA, json=_corp(recrutare)).status_code == 422


def test_optionalele_nu_au_tutoriate(client, db, orar, campanie):
    pachet = _grupa(db, "Optionale an 1 - INFO", "optional", specializare=None, an_studiu=None)
    orar.grupe[pachet.nume] = pachet
    x = ora(db, orar, pachet.nume, "BD", "Marti", 16, 18)
    db.add(OraGrupa(id_ora=x.id_ora, id_grupa=orar.grupe["Seria 13"].id_grupa))
    db.commit()
    materii = client.get(f"{URL}/campanie/{campanie}/materii").json()["materii"]
    assert ("BD", "INFO", 1) not in {(m["materie"], m["specializare"], m["an_studiu"]) for m in materii}
    assert ("ProgAlgo", "INFO", 1) in {(m["materie"], m["specializare"], m["an_studiu"]) for m in materii}


@pytest.fixture
def engleza(client, db, orar, campanie):
    """Ca `recrutare`, cu o serie INFO-EN în anul 1 care are „AlgorithmProgr” (ProgAlgo, în engleză)."""
    spec = _grupa(db, "INFO-EN", "specializare", specializare="INFO-EN", an_studiu=None)
    s15 = orar.grupe["Seria 15"] = _grupa(db, "Seria 15", "serie", spec, specializare="INFO-EN")
    orar.grupe["Grupa 151"] = _grupa(db, "Grupa 151", "grupa", s15, specializare="INFO-EN", nr=20)
    m = orar.materii["AlgorithmProgr"] = Materie(nume="AlgorithmProgr", slug="algorithmprogr")
    db.add(m)
    db.flush()
    ora(db, orar, "Grupa 151", "AlgorithmProgr", "Joi", 8, 10)
    db.commit()
    p = pozitie(client, campanie, orar, "ProgAlgo")
    q = client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "text", "text": "De ce?", "obligatorie": True})
    assert client.post(f"{URL}/campanie/{campanie}/stare", json={"stare": "recrutare_deschisa"}).status_code == 200
    return {"pozitii": (p["id"],), "q": q.json()["intrebari"][0]["id"], "campanie": campanie, "pozitie": p}


def test_materiile_info_en_sunt_la_comun_cu_info_sub_numele_in_romana(client, engleza):
    materii = client.get(f"{URL}/campanie/{engleza['campanie']}/materii").json()["materii"]
    assert {m["specializare"] for m in materii} >= {"INFO"} and "INFO-EN" not in {m["specializare"] for m in materii}
    assert "AlgorithmProgr" not in {m["materie"] for m in materii}
    assert engleza["pozitie"]["serii"] == ["13", "14", "15"]


def test_planificarea_are_grupele_info_en_ca_tinte(client, db, engleza):
    from app.db.models import CampanieTutoriate
    from app.tutoriate.date import incarca_instanta

    inst = incarca_instanta(db, db.get(CampanieTutoriate, engleza["campanie"]))
    assert "Grupa 151" in {g.nume for g in inst.pozitii[0].grupe}


def test_engleza_se_intreaba_la_info_2_3_si_da_cere_certificat(client, db, fa_cookie, orar, engleza):
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    assert client.get(APLICA).json()["intreaba_engleza"] is True
    corp = _corp(engleza)
    r = client.post(APLICA, json={**corp, "preda_engleza": True})
    assert r.status_code == 422 and "certificat" in r.json()["detail"]
    assert client.post(CERT, files={"fisier": ("b2.pdf", PDF, "application/pdf")}).status_code == 201
    a = client.post(APLICA, json={**corp, "preda_engleza": True})
    assert a.status_code == 200, a.text
    assert a.json()["preda_engleza"] is True and a.json()["certificat"]["nume"] == "b2.pdf"
    assert client.delete(CERT).status_code == 422  # aplicația îl cere
    assert client.post(APLICA, json=corp).json()["preda_engleza"] is False  # „nu” nu cere nimic


def test_engleza_nu_se_intreaba_in_afara_info_2_3(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 101")
    assert client.get(APLICA).json()["intreaba_engleza"] is False


def test_certificatul_accepta_doar_pdf_si_imagini(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    assert client.post(CERT, files={"fisier": ("x.html", b"<html>", "text/html")}).status_code == 415
    assert client.post(CERT, files={"fisier": ("x.pdf", b"%PDF" + b"0" * (5 * 1024 * 1024), "application/pdf")}).status_code == 413
    assert client.post(CERT, files={"fisier": ("x.png", b"\x89PNG\r\n\x1a\n...", "image/png")}).status_code == 201
    r = client.get(CERT)
    assert r.content.startswith(b"\x89PNG") and r.headers["content-disposition"].startswith("attachment")
    assert client.get(APLICA).json()["certificat"]["nume"] == "x.png"
    assert client.delete(CERT).status_code == 204 and client.get(CERT).status_code == 404


def test_responsabilul_descarca_certificatul(client, db, fa_cookie, orar, engleza):
    from .conftest import ca

    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    client.post(CERT, files={"fisier": ("b2.pdf", PDF, "application/pdf")})
    assert client.post(APLICA, json={**_corp(engleza), "preda_engleza": True}).status_code == 200
    aid = db.query(AplicatieTutoriat).one().id_aplicatie
    assert client.get(f"{URL}/aplicatii/{aid}/certificat").status_code == 403  # studentul nu e responsabil
    ca(client, fa_cookie(True, sub="admin"))
    assert client.get(f"{URL}/aplicatii/{aid}").json()["certificat"]["nume"] == "b2.pdf"
    assert client.get(f"{URL}/aplicatii/{aid}/certificat").content == PDF


def test_orele_de_practica_maxime_pe_specializare_si_an():
    from app.domain.tutoriate import ore_practica_maxime

    for spec in ("MATE", "MATE-APL", "MATE-INFO"):
        assert ore_practica_maxime(spec, 2) == ore_practica_maxime(spec, 3) == 125
    assert ore_practica_maxime("INFO", 2) == ore_practica_maxime("INFO-EN", 3) == 160
    assert [ore_practica_maxime("CTI", an) for an in (2, 3, 4)] == [180, 180, 180]
    # în afara anilor știuți (sau fără grupă): maximul general
    assert ore_practica_maxime("MATE", 4) == ore_practica_maxime(None, None) == 180


def test_grupele_de_anul_1_nu_apar_in_formular(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    """#63: anul 1 nu are ani mai mici de învățat: grupele „1XX” lipsesc din listă și sunt refuzate."""
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    f = client.get(APLICA).json()
    nume = {g["nume"] for g in f["grupe"]}
    assert "Grupa 231" in nume and not {"Grupa 131", "Grupa 132", "Grupa 101"} & nume
    g131 = orar.grupe["Grupa 131"].id_grupa
    r = client.post(APLICA, json={**_corp(recrutare), "id_grupa": g131})
    assert r.status_code == 422 and "anul 1" in r.json()["detail"]
