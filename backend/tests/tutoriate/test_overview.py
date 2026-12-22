"""#23: cardul „Tutoriate” din Overview."""
from __future__ import annotations

from .conftest import URL, ca, pozitie


def test_cardul_apare_doar_cu_permisiunea_tutoriate(client, fa_cookie):
    ca(client, fa_cookie(False, sub="ana", client=["structura"]))
    assert client.get("/api/admin/overview").json()["tutoriate"] is None
    ca(client, fa_cookie(False, sub="ana", client=["responsabil-tutoriate"]))
    assert client.get("/api/admin/overview").json()["tutoriate"] == {"campanie": None, "aplicatii_noi": 0, "de_gestionat": None}


def test_cardul_arata_campania_curenta(client, campanie, orar):
    pozitie(client, campanie, orar, "ProgAlgo")
    client.post(f"{URL}/campanie/{campanie}/stare", json={"stare": "recrutare_deschisa"})
    t = client.get("/api/admin/overview").json()["tutoriate"]
    assert t["campanie"]["stare"] == "recrutare_deschisa"
    assert (t["campanie"]["pozitii"], t["aplicatii_noi"]) == (1, 0)
