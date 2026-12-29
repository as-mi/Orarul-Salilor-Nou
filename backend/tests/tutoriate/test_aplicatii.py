"""#27: lista aplicațiilor pentru responsabili."""
from __future__ import annotations

from app.auth import COOKIE_NAME

from .conftest import URL, ca
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401


def _aplicatii(client, db, fa_cookie, orar, r, n=1):
    for i in range(n):
        _student(client, db, fa_cookie, orar, sub=f"s{i}")
        assert client.post(APLICA, json=_corp(r)).status_code == 200


def test_lista_si_detaliile(client, db, fa_cookie, cookie_student, orar, recrutare):  # noqa: F811
    _aplicatii(client, db, fa_cookie, orar, recrutare)
    ca(client, fa_cookie(True, sub="admin"))
    pagina = client.get(f"{URL}/campanie/{recrutare['campanie']}/aplicatii").json()
    assert pagina["total"] == 1
    a = pagina["aplicatii"][0]
    assert (a["grupa"], a["an_studiu"], a["eligibil"], a["nr_nu_pot"], a["nr_nu_prefer"]) == ("Grupa 231", 2, True, 1, 0)
    d = client.get(f"{URL}/aplicatii/{a['id']}").json()
    assert d["raspunsuri"] == [{"intrebare": "De ce?", "raspuns": "Îmi place să explic."}]
    assert d["disponibilitate"] == [{"zi": "Luni", "slot": 8, "stare": "nu_pot"}]
    assert (d["telefon"], d["email_contact"], d["ore_practica"]) == ("0722 123 456", "tutor@s.unibuc.ro", 20)
    assert (d["materii"][0]["nota_obtinuta"], d["materii"][0]["tip_sala"]) == (9, "seminar")


def test_filtrele_si_cautarea(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _aplicatii(client, db, fa_cookie, orar, recrutare, n=2)
    ca(client, fa_cookie(True, sub="admin"))
    baza = f"{URL}/campanie/{recrutare['campanie']}/aplicatii"
    assert client.get(f"{baza}?stare=acceptat").json()["total"] == 0
    assert client.get(f"{baza}?eligibil=da").json()["total"] == 2
    assert client.get(f"{baza}?eligibil=derogare").json()["total"] == 0
    assert client.get(f"{baza}?pozitie={recrutare['pozitii'][1]}").json()["total"] == 0
    assert client.get(f"{baza}?q=test").json()["total"] == 2
    assert client.get(f"{baza}?q=altcineva").json()["total"] == 0


def test_paginarea(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _aplicatii(client, db, fa_cookie, orar, recrutare, n=3)
    ca(client, fa_cookie(True, sub="admin"))
    baza = f"{URL}/campanie/{recrutare['campanie']}/aplicatii?pe_pagina=2"
    p1, p2 = client.get(f"{baza}&pagina=1").json(), client.get(f"{baza}&pagina=2").json()
    assert (p1["total"], len(p1["aplicatii"]), len(p2["aplicatii"])) == (3, 2, 1)


def test_datele_personale_cer_permisiunea_tutoriate(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _aplicatii(client, db, fa_cookie, orar, recrutare)
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="alt", client=["sesizari"]))
    assert client.get(f"{URL}/campanie/{recrutare['campanie']}/aplicatii").status_code == 403
