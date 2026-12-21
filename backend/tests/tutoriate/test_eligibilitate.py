"""#26: eligibilitatea (funcție pură) și cererea de derogare, verificată pe server."""
from __future__ import annotations

import pytest

from app.domain.tutoriate import eligibilitate

from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401


@pytest.mark.parametrize("an,spec,ok,motiv", [
    (2, "INFO", True, None),
    (3, "INFO", True, None),
    (1, "INFO", False, "Ești în anul 1; materia e în anul 1."),
    (2, "MATE", False, "Ești la MATE; materia e la INFO."),
    (None, "INFO", False, "Grupa ta nu are anul sau specializarea cunoscute."),
    (2, None, False, "Grupa ta nu are anul sau specializarea cunoscute."),
])
def test_regula_de_eligibilitate(an, spec, ok, motiv):
    assert eligibilitate(an, spec, 1, "INFO") == (ok, motiv)


def test_formularul_arata_motivul_pentru_materiile_neeligibile(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 131")
    p = client.get(APLICA).json()["pozitii"][0]
    assert (p["eligibil"], p["motiv"]) == (False, "Ești în anul 1; materia e în anul 1.")


def test_serverul_refuza_materia_neeligibila_fara_derogare(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 101")  # MATE anul 1
    r = client.post(APLICA, json=_corp(recrutare))
    assert r.status_code == 422 and "derogare" in r.json()["detail"]


def test_derogarea_ceruta_se_salveaza(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 101")
    corp = _corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "justificare_derogare": "Am 10 la ProgAlgo."}])
    a = client.post(APLICA, json=corp).json()
    m = a["materii"][0]
    assert (m["eligibil"], m["stare_derogare"], m["justificare"]) == (False, "ceruta", "Am 10 la ProgAlgo.")


def test_eligibilul_nu_are_derogare(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar, grupa="Grupa 231")
    corp = _corp(recrutare, materii=[{"id_pozitie": recrutare["pozitii"][0], "justificare_derogare": "inutil"}])
    m = client.post(APLICA, json=corp).json()["materii"][0]
    assert (m["eligibil"], m["stare_derogare"]) == (True, None)
