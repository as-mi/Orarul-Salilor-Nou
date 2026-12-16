"""Cookie-ul de sesiune e `Secure` doar când site-ul e servit prin HTTPS (producția)."""

import pytest

from app import config
from app.auth import COOKIE_NAME


@pytest.mark.parametrize(("url", "secure"), [("https://orar.exemplu.ro", True), ("http://localhost:8347", False)])
def test_cookie_secure_dupa_url(client, monkeypatch, url, secure):
    monkeypatch.setenv("ORAR_DEV_USER", "1")
    monkeypatch.setenv("ORAR_BACKEND_URL", url)
    monkeypatch.setattr(config, "_config", None)  # configurația e citită o dată; o reconstruim
    r = client.get("/auth/login", follow_redirects=False)
    assert r.status_code == 302
    [cookie] = [c for c in r.headers.get_list("set-cookie") if c.startswith(f"{COOKIE_NAME}=")]
    assert ("secure" in cookie.lower()) is secure
