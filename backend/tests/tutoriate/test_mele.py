"""#35: „Tutoriatele mele” — programul, următoarea ședință, linkurile validate, garda."""
from __future__ import annotations

from datetime import date, datetime, time

import pytest

from app.db.models import Tutor, User
from app.domain.sedinte_tutoriat import ExceptieSedinta, sedinte, urmatoarea

from .conftest import ca
from .test_publice import _tut

MELE = "/api/tutoriate/mele"


def _tutor(client, db, fa_cookie, sub: str, t=None) -> User:  # noqa: ANN001
    ca(client, fa_cookie(False, sub=sub))
    client.get("/api/me")
    u = db.query(User).filter_by(sso_sub=sub).one()
    if t is not None:
        db.add(Tutor(id_user=u.id, id_tutoriat=t.id_tutoriat))
        db.commit()
    return u


def test_tutorul_isi_vede_tutoriatele_cu_urmatoarea_sedinta(client, db, orar, fa_cookie):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "ana", t)
    r = client.get(MELE).json()["tutoriate"]
    assert [x["materie"] for x in r] == ["ProgAlgo"]
    assert r[0]["urmatoarea_sedinta"] is not None


def test_cine_nu_tine_tutoriate_vede_o_lista_goala(client, db, orar, fa_cookie):
    _tut(db)
    _tutor(client, db, fa_cookie, "fara")
    assert client.get(MELE).json() == {"tutoriate": []}


def test_anonim_401(client, orar):
    client.cookies.clear()
    assert client.get(MELE).status_code == 401


def test_tutorul_isi_editeaza_linkurile(client, db, orar, fa_cookie):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "ana", t)
    corp = {"link_whatsapp": "https://chat.whatsapp.com/AbCdEf123456", "link_github": "https://github.com/asmi-fmi/progalgo",
            "descriere": "  Recapitulare înainte de parțial  "}
    r = client.put(f"/api/tutoriate/{t.id_tutoriat}", json=corp).json()
    assert (r["link_github"], r["descriere"]) == (corp["link_github"], "Recapitulare înainte de parțial")
    # un câmp omis rămâne; unul gol se șterge
    r = client.put(f"/api/tutoriate/{t.id_tutoriat}", json={"link_github": ""}).json()
    assert (r["link_github"], r["link_whatsapp"]) == (None, corp["link_whatsapp"])


@pytest.mark.parametrize("corp", [
    {"link_whatsapp": "https://wa.me/40712345678"},
    {"link_whatsapp": "http://chat.whatsapp.com/AbCdEf123456"},
    {"link_github": "https://gitlab.com/a/b"},
    {"link_github": "javascript:alert(1)"},
])
def test_linkurile_invalide_sunt_refuzate(client, db, orar, fa_cookie, corp):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "ana", t)
    assert client.put(f"/api/tutoriate/{t.id_tutoriat}", json=corp).status_code == 422


def test_un_tutor_nu_editeaza_tutoriatul_altcuiva(client, db, orar, fa_cookie):
    t, altul = _tut(db), _tut(db, materie="Analiza")
    _tutor(client, db, fa_cookie, "ana", t)
    assert client.put(f"/api/tutoriate/{altul.id_tutoriat}", json={"descriere": "x"}).status_code == 403


def test_sedintele_cu_exceptii_si_urmatoarea():
    zile = [date(2026, 10, 6), date(2026, 10, 13), date(2026, 10, 20)]  # marți
    ex = [ExceptieSedinta(date(2026, 10, 6), "anulat"),
          ExceptieSedinta(date(2026, 10, 13), "mutat", date(2026, 10, 15), time(16), time(18), "S.211")]
    lista = sedinte(zile, 1, time(14), time(16), "S.101", ex)
    assert [(x.data, x.inceput, x.sala) for x in lista] == [
        (date(2026, 10, 15), time(16), "S.211"), (date(2026, 10, 20), time(14), "S.101"),
    ]
    assert urmatoarea(lista, datetime(2026, 10, 15, 17)).data == date(2026, 10, 15)
    assert urmatoarea(lista, datetime(2026, 10, 15, 18, 1)).data == date(2026, 10, 20)
    assert urmatoarea(lista, datetime(2026, 11, 1)) is None
