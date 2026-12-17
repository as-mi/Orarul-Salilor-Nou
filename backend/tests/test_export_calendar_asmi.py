"""Exportul Calendarului ASMI pe roluri: „Calendar ASMI” (oricine), „Calendar voluntari ASMI”,
„Calendar CDDD ASMI”; fișier `.ics` și abonament, cu rolul reverificat la fiecare feed."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.auth import COOKIE_NAME
from app.db.models import User

from .conftest import _cookie
from .test_export import _evenimente

ZI = (date.today() + timedelta(days=10)).isoformat()


def _eveniment(client, titlu: str, **kw) -> None:
    r = client.post("/api/admin/calendar", json={"titlu": titlu, "inceput": f"{ZI}T18:00", "sfarsit": f"{ZI}T20:00", **kw})
    assert r.status_code == 200, r.text


def _date(client) -> None:
    _eveniment(client, "Balul bobocilor", tip_loc="extern", loc="Club Control", link="https://asmi.ro/bal")
    _eveniment(client, "Ședință voluntari", public=False, publicuri=[{"tip": "rol", "valoare": "voluntar"}],
               tip_loc="online", loc="Google Meet", link_loc="https://meet.google.com/abc-defg-hij")
    _eveniment(client, "Ședință CDDD", public=False, publicuri=[{"tip": "rol", "valoare": "cddd"}])
    _eveniment(client, "Pentru anul 1", public=False, publicuri=[{"tip": "an", "valoare": "licenta:1"}])


def _titluri(ics: str) -> set[str]:
    return {e["SUMMARY"] for e in _evenimente(ics)}


def _logat(client, sub: str, realm: list[str], admin: bool = False) -> None:
    client.cookies.set(COOKIE_NAME, _cookie(admin, sub=sub, email=f"{sub}@asmi.ro", realm=realm))


def test_variantele_dupa_rol(client):
    client.cookies.clear()
    assert [v["nume"] for v in client.get("/api/export/calendar-asmi").json()["variante"]] == ["Calendar ASMI"]
    _logat(client, "ana", ["student", "voluntar"])
    assert [v["id"] for v in client.get("/api/export/calendar-asmi").json()["variante"]] == ["public", "voluntari"]
    _logat(client, "ion", ["student", "cddd"])
    assert [v["id"] for v in client.get("/api/export/calendar-asmi").json()["variante"]] == ["public", "cddd"]
    _logat(client, "sef", [], admin=True)
    assert len(client.get("/api/export/calendar-asmi").json()["variante"]) == 3


def test_fisierul_pe_fiecare_varianta(client):
    _date(client)
    client.cookies.clear()
    r = client.post("/api/export/calendar-asmi/fisier", json={})
    assert r.status_code == 200
    assert "Calendar%20ASMI.ics" in r.headers["content-disposition"]
    ics = r.text
    assert "X-WR-CALNAME:Calendar ASMI\r\n" in ics
    assert _titluri(ics) == {"Balul bobocilor"}
    bal = _evenimente(ics)[0]
    assert bal["LOCATION"] == "Club Control" and "https://asmi.ro/bal" in bal["DESCRIPTION"].replace("\\", "")
    assert client.post("/api/export/calendar-asmi/fisier", json={"varianta": "voluntari"}).status_code == 403

    _logat(client, "ana", ["student", "voluntar"])
    ics = client.post("/api/export/calendar-asmi/fisier", json={"varianta": "voluntari"}).text
    assert "X-WR-CALNAME:Calendar voluntari ASMI\r\n" in ics
    assert _titluri(ics) == {"Balul bobocilor", "Ședință voluntari"}
    sedinta = next(e for e in _evenimente(ics) if e["SUMMARY"] == "Ședință voluntari")
    assert sedinta["LOCATION"] == "https://meet.google.com/abc-defg-hij"
    assert client.post("/api/export/calendar-asmi/fisier", json={"varianta": "cddd"}).status_code == 403

    _logat(client, "ion", ["student", "cddd"])
    ics = client.post("/api/export/calendar-asmi/fisier", json={"varianta": "cddd"}).text
    assert "X-WR-CALNAME:Calendar CDDD ASMI\r\n" in ics
    assert _titluri(ics) == {"Balul bobocilor", "Ședință CDDD"}


def test_abonamentul_reverifica_rolul(client, db):
    _date(client)
    client.cookies.clear()
    public1 = client.post("/api/export/calendar-asmi/abonament", json={}).json()
    _logat(client, "ana", ["student", "voluntar"])
    assert client.post("/api/export/calendar-asmi/abonament", json={}).json()["url"] == public1["url"]  # un link comun
    vol = client.post("/api/export/calendar-asmi/abonament", json={"varianta": "voluntari"}).json()
    assert vol["nume"] == "Calendar voluntari ASMI" and vol["url"] != public1["url"]
    assert client.post("/api/export/calendar-asmi/abonament", json={"varianta": "voluntari"}).json()["url"] == vol["url"]
    assert vol["google"].startswith("https://calendar.google.com/calendar/r?cid=webcal")

    client.cookies.clear()  # feed-ul se citește fără cookie
    cale = vol["url"].split("/api/", 1)[1]
    feed = client.get(f"/api/{cale}").text
    assert "X-WR-CALNAME:Calendar voluntari ASMI\r\n" in feed
    assert _titluri(feed) == {"Balul bobocilor", "Ședință voluntari"}

    # contul nu mai are rolul (la ultima conectare): feed-ul păstrează numele, dar doar evenimentele publice
    u = db.scalar(select(User).where(User.sso_sub == "ana"))
    u.roluri_sso = '{"realm": ["student"], "client": []}'
    db.commit()
    feed = client.get(f"/api/{cale}").text
    assert "X-WR-CALNAME:Calendar voluntari ASMI\r\n" in feed
    assert _titluri(feed) == {"Balul bobocilor"}

    feed = client.get(f"/api/{public1['url'].split('/api/', 1)[1]}").text
    assert _titluri(feed) == {"Balul bobocilor"}


def test_adminul_din_sso_primeste_varianta_in_feed(client, db):
    """Adminul (rolul de admin din SSO) poate cere orice variantă; feed-ul îl recunoaște tot după SSO."""
    _date(client)
    _logat(client, "sef", ["student", "asmi-admin"], admin=True)
    ab = client.post("/api/export/calendar-asmi/abonament", json={"varianta": "cddd"}).json()
    u = db.scalar(select(User).where(User.sso_sub == "sef"))
    u.rol = "student"  # rolul local din Orar nu contează
    db.commit()
    client.cookies.clear()
    feed = client.get(f"/api/{ab['url'].split('/api/', 1)[1]}").text
    assert _titluri(feed) == {"Balul bobocilor", "Ședință CDDD"}
