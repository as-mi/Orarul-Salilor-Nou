"""#37: anunțuri pe tutoriat."""
from __future__ import annotations

from datetime import datetime, timedelta

from app.db.models import TutoriatAnunt
from app.tutoriate.exceptii_orar import anunturi_noi

from .conftest import ca
from .test_mele import _tutor
from .test_publice import PUBLIC, _tut


def test_tutorul_publica_si_sterge_un_anunt(client, db, orar, fa_cookie):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "ana", t)
    url = f"/api/tutoriate/{t.id_tutoriat}/anunturi"
    a = client.post(url, json={"text": "  <b>Recursivitate</b> joi  "}).json()
    # textul rămâne text: nimic nu se interpretează sau se curăță pe server, doar spațiile
    assert a["text"] == "<b>Recursivitate</b> joi"
    assert client.get(PUBLIC).json()["tutoriate"][0]["ultimul_anunt"]["text"] == a["text"]
    assert client.delete(f"{url}/{a['id']}").json() == {"ok": True}
    assert client.delete(f"{url}/{a['id']}").status_code == 404


def test_limita_de_1000_de_caractere_si_textul_gol(client, db, orar, fa_cookie):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "ana", t)
    url = f"/api/tutoriate/{t.id_tutoriat}/anunturi"
    assert client.post(url, json={"text": "x" * 1001}).status_code == 422
    assert client.post(url, json={"text": "x" * 1000}).status_code == 200
    assert client.post(url, json={"text": "   "}).status_code == 422


def test_doar_tutorii_si_responsabilii(client, db, orar, fa_cookie):
    t = _tut(db)
    _tutor(client, db, fa_cookie, "strain")
    url = f"/api/tutoriate/{t.id_tutoriat}/anunturi"
    assert client.post(url, json={"text": "x"}).status_code == 403
    ca(client, fa_cookie(True, sub="admin"))
    a = client.post(url, json={"text": "de la responsabil"})
    assert a.status_code == 200
    _tutor(client, db, fa_cookie, "strain")
    assert client.delete(f"{url}/{a.json()['id']}").status_code == 403


def test_anunt_nou_7_zile(db, orar):
    t = _tut(db)
    acum = datetime(2026, 10, 20, 12)
    db.add(TutoriatAnunt(id_tutoriat=t.id_tutoriat, text="x", creat_la=acum - timedelta(days=6)))
    db.commit()
    assert anunturi_noi(db, [t.id_tutoriat], acum) == {t.id_tutoriat}
    assert anunturi_noi(db, [t.id_tutoriat], acum + timedelta(days=2)) == set()
