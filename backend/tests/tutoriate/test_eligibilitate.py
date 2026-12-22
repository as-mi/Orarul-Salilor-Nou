"""Cine poate ține tutoriat la ce: anii strict mai mici, aceeași specializare, fără master;
INFO anii 2–3 și la INFO-EN, în engleză, cu certificat B2+. Formularul arată doar ce e eligibil."""
from __future__ import annotations

import pytest

from app.db.models import AplicatieTutoriat, OraGrupa
from app.domain.tutoriate import cere_engleza, e_master, eligibilitate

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
    (2, "INFO", 1, "INFO-EN", True, None),
    (3, "INFO", 1, "INFO-EN", True, None),
    (4, "INFO", 1, "INFO-EN", False, "Ești la INFO; materia e la INFO-EN."),
    (2, "CTI", 1, "INFO-EN", False, "Ești la CTI; materia e la INFO-EN."),
    (None, "INFO", 1, "INFO", False, "Grupa ta nu are anul sau specializarea cunoscute."),
    (2, None, 1, "INFO", False, "Grupa ta nu are anul sau specializarea cunoscute."),
])
def test_regula_de_eligibilitate(an, spec, an_p, spec_p, ok, motiv):
    assert eligibilitate(an, spec, an_p, spec_p) == (ok, motiv)


def test_masterul_nu_tine_tutoriate():
    assert e_master("Master 412 (NLP - Natural Language Processing)") and not e_master("Grupa 231")
    assert eligibilitate(2, "INFO", 1, "INFO", master=True) == (False, "Studenții de la master nu pot ține tutoriate.")


def test_engleza_doar_din_alta_specializare():
    assert cere_engleza("INFO", "INFO-EN") and not cere_engleza("INFO-EN", "INFO-EN") and not cere_engleza("INFO", "INFO")


def test_formularul_arata_doar_materiile_eligibile(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 131")
    assert client.get(APLICA).json()["pozitii"] == []
    _student(client, db, fa_cookie, orar, grupa="Grupa 231", sub="al-doilea")
    assert {p["materie"] for p in client.get(APLICA).json()["pozitii"]} == {"ProgAlgo", "Analiza"}


def test_serverul_refuza_materia_neeligibila(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 101")  # MATE anul 1
    corp = _corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "justificare_derogare": "Am 10."}])
    r = client.post(APLICA, json=corp)
    assert r.status_code == 422 and "materia e în anul 1" in r.json()["detail"]


def test_masterandul_nu_poate_aplica(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    orar.grupe["Master 512"] = _grupa(db, "Master 512 (NLP)", "grupa", orar.grupe["Seria 23"], an_studiu=2)
    db.commit()
    _student(client, db, fa_cookie, orar, grupa="Master 512")
    f = client.get(APLICA).json()
    assert (f["deschis"], f["motiv"]) == (False, "Studenții de la master nu pot ține tutoriate.")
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
    """Ca `recrutare`, plus o poziție la INFO-EN anul 1 (ProgAlgo, Grupa 151): `pozitii[0]` e cea în engleză."""
    spec = _grupa(db, "INFO-EN", "specializare", specializare="INFO-EN", an_studiu=None)
    s15 = _grupa(db, "Seria 15", "serie", spec, specializare="INFO-EN")
    orar.grupe["Grupa 151"] = _grupa(db, "Grupa 151", "grupa", s15, specializare="INFO-EN", nr=20)
    ora(db, orar, "Grupa 151", "ProgAlgo", "Joi", 8, 10)
    db.commit()
    en = pozitie(client, campanie, orar, "ProgAlgo", specializare="INFO-EN")
    ro = pozitie(client, campanie, orar, "ProgAlgo")
    q = client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "text", "text": "De ce?", "obligatorie": True})
    assert client.post(f"{URL}/campanie/{campanie}/stare", json={"stare": "recrutare_deschisa"}).status_code == 200
    return {"pozitii": (en["id"], ro["id"]), "q": q.json()["intrebari"][0]["id"], "campanie": campanie}


def test_info_en_cere_bifa_si_certificat(client, db, fa_cookie, orar, engleza):
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    assert {(p["specializare"], p["in_engleza"]) for p in client.get(APLICA).json()["pozitii"]} == {
        ("INFO-EN", True), ("INFO", False)}
    corp = _corp(engleza)
    r = client.post(APLICA, json=corp)
    assert r.status_code == 422 and "predai în engleză" in r.json()["detail"]
    r = client.post(APLICA, json={**corp, "preda_engleza": True})
    assert r.status_code == 422 and "certificat" in r.json()["detail"]
    assert client.post(CERT, files={"fisier": ("b2.pdf", PDF, "application/pdf")}).status_code == 201
    a = client.post(APLICA, json={**corp, "preda_engleza": True})
    assert a.status_code == 200, a.text
    assert a.json()["preda_engleza"] is True and a.json()["certificat"]["nume"] == "b2.pdf"
    assert client.delete(CERT).status_code == 422  # aplicația îl cere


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
