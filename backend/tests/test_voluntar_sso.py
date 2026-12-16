"""Rolul local „voluntar” vine singur din SSO: rolul de realm `voluntar`, pe care Keycloak îl dă
oricărui email @asmi.ro verificat (csv-role-mapper, linia `*@asmi.ro,voluntar`)."""
from __future__ import annotations

from sqlalchemy import select

from app.auth import COOKIE_NAME
from app.db.models import User


def _cont(client, fa_cookie, db, sub: str, realm: list[str]) -> User:
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub=sub, email=f"{sub}@asmi.ro", realm=realm))
    assert client.get("/api/eu/cont").status_code == 200
    db.expire_all()
    return db.scalar(select(User).where(User.sso_sub == sub))


def test_studentul_cu_rolul_din_sso_devine_voluntar(client, fa_cookie, db):
    assert _cont(client, fa_cookie, db, "ana", ["student", "voluntar"]).rol == "voluntar"
    assert _cont(client, fa_cookie, db, "ion", ["student"]).rol == "student"


def test_un_cont_existent_devine_voluntar_la_urmatoarea_cerere(client, fa_cookie, db):
    assert _cont(client, fa_cookie, db, "ana", ["student"]).rol == "student"
    assert _cont(client, fa_cookie, db, "ana", ["student", "voluntar"]).rol == "voluntar"


def test_profesorul_ramane_profesor_si_rolul_nu_se_retrage(client, fa_cookie, db):
    u = _cont(client, fa_cookie, db, "prof", ["student"])
    u.rol = "profesor"
    db.commit()
    assert _cont(client, fa_cookie, db, "prof", ["voluntar"]).rol == "profesor"

    # SSO nu mai trimite rolul: „voluntar” rămâne (retragerea e decizia unui admin)
    assert _cont(client, fa_cookie, db, "ana", ["voluntar"]).rol == "voluntar"
    assert _cont(client, fa_cookie, db, "ana", ["student"]).rol == "voluntar"
