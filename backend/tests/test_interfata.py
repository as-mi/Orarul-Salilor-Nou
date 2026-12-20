"""„Customizează interfața”: teme pe perioade pentru fundal și banda footerului."""
from __future__ import annotations

import io
from datetime import date

import pytest
from PIL import Image

from app.auth import COOKIE_NAME
from app.interfata import acopera, durata_zile

ADMIN = "/api/admin/interfata"


def _ca(client, cookie: str | None) -> None:
    client.cookies.clear()
    if cookie:
        client.cookies.set(COOKIE_NAME, cookie)


def _imagine(fmt: str, marime=(32, 16)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", marime, (255, 0, 0, 255)).save(buf, format=fmt)
    return buf.getvalue()


def _tema(**campuri) -> dict:
    return {
        "nume": "Sania lui Moș Crăciun",
        "zona": "footer",
        "de_la": "2026-11-29",
        "pana_la": "2027-01-07",
        "anual": True,
        "sursa": "predefinit",
        "cheie_predefinita": "sanie",
        "miscare": "traverseaza",
        **campuri,
    }


def _creeaza(client, **campuri) -> dict:
    r = client.post(ADMIN, json=_tema(**campuri))
    assert r.status_code == 201, r.text
    return r.json()


def _pe_data(client, zi: str) -> dict:
    r = client.get(f"{ADMIN}/calendar", params={"data": zi})
    assert r.status_code == 200, r.text
    return r.json()


def _incarca(client, continut: bytes, nume="sanie.png", tip="image/png"):
    return client.post(f"{ADMIN}/fisiere", files={"fisier": (nume, continut, tip)})


# ------------------------------------------------------------ perioadele


@pytest.mark.parametrize(
    ("zi", "da"),
    [("2026-11-28", False), ("2026-11-29", True), ("2026-12-31", True), ("2027-01-05", True),
     ("2027-01-07", True), ("2027-01-08", False), ("2030-12-25", True)],
)
def test_perioada_anuala_peste_anul_nou(zi, da):
    assert acopera(date(2026, 11, 29), date(2027, 1, 7), True, date.fromisoformat(zi)) is da


def test_perioada_fara_repetare_tine_doar_in_anul_ei():
    assert acopera(date(2026, 2, 1), date(2026, 4, 30), False, date(2026, 3, 10))
    assert not acopera(date(2026, 2, 1), date(2026, 4, 30), False, date(2027, 3, 10))


def test_durata_perioadei_anuale_peste_anul_nou():
    assert durata_zile(date(2026, 11, 29), date(2027, 1, 7), True) == 39
    assert durata_zile(date(2026, 12, 24), date(2026, 12, 26), True) == 2


def test_fara_teme_se_vede_aspectul_implicit(client):
    assert _pe_data(client, "2026-12-15") == {"data": "2026-12-15", "fundal": None, "footer": None}
    assert client.get("/api/interfata").json() == {"fundal": None, "footer": None}


def test_tema_apare_doar_in_perioada_ei(client):
    _creeaza(client)
    _creeaza(client, nume="Caravana EDU", de_la="2026-02-01", pana_la="2026-04-30",
             cheie_predefinita="dubita", text="CARAVANA EDU")
    assert _pe_data(client, "2026-12-15")["footer"]["nume"] == "Sania lui Moș Crăciun"
    martie = _pe_data(client, "2027-03-10")["footer"]
    assert martie["nume"] == "Caravana EDU" and martie["text"] == "CARAVANA EDU"
    assert _pe_data(client, "2027-06-10")["footer"] is None
    assert _pe_data(client, "2026-12-15")["fundal"] is None  # zonele sunt independente


def test_perioada_mai_scurta_castiga(client):
    _creeaza(client, nume="Decembrie", de_la="2026-12-01", pana_la="2026-12-31")
    _creeaza(client, nume="Crăciun", de_la="2026-12-24", pana_la="2026-12-26")
    assert _pe_data(client, "2026-12-25")["footer"]["nume"] == "Crăciun"
    assert _pe_data(client, "2026-12-27")["footer"]["nume"] == "Decembrie"


def test_tema_inactiva_e_ignorata(client):
    t = _creeaza(client)
    client.put(f"{ADMIN}/{t['id']}", json=_tema(activa=False))
    assert _pe_data(client, "2026-12-15")["footer"] is None


def test_ruta_publica_arata_tema_de_azi_fara_cont(client):
    azi = date.today()
    _creeaza(client, zona="fundal", cheie_predefinita="zapada", miscare="model", anual=False,
             de_la=azi.isoformat(), pana_la=azi.isoformat())
    _ca(client, None)
    r = client.get("/api/interfata").json()
    assert r["fundal"]["cheie_predefinita"] == "zapada" and r["footer"] is None
    # vizitatorul nu primește detaliile de administrare
    assert "creat_de" not in r["fundal"] and "activa" not in r["fundal"]


# ------------------------------------------------------------ permisiunea


def test_fara_permisiunea_interfata_nu_intri(client, cookie_student, fa_cookie):
    _ca(client, None)
    assert client.get(ADMIN).status_code == 401
    _ca(client, cookie_student)
    assert client.get(ADMIN).status_code == 403
    _ca(client, fa_cookie(False, sub="s", client=["sesizari"]))
    assert client.get(ADMIN).status_code == 403


def test_permisiunea_interfata_acordata_deschide_sectiunea(client, fa_cookie):
    r = client.get("/api/admin/utilizatori").json()
    assert "interfata" in {c["cheie"] for c in r["chei"]}
    _ca(client, fa_cookie(False, sub="pr", nume="PR", email="pr@asmi.ro"))
    client.get("/api/me")  # creează contul
    _ca(client, fa_cookie(True, sub="adm"))
    uid = next(u["id"] for u in client.get("/api/admin/utilizatori").json()["utilizatori"] if u["nume"] == "PR")
    assert client.put(f"/api/admin/utilizatori/{uid}/permisiuni", json={"chei": ["interfata"]}).status_code == 200
    _ca(client, fa_cookie(False, sub="pr", nume="PR", email="pr@asmi.ro"))
    assert client.get(ADMIN).status_code == 200
    assert "interfata" in client.get("/api/me").json()["permisiuni"]


# ------------------------------------------------------------ validarea


@pytest.mark.parametrize(
    "gresit",
    [{"zona": "antet"}, {"miscare": "zboara"}, {"cheie_predefinita": None}, {"cheie_predefinita": "dragon"},
     {"sursa": "imagine", "id_fisier": None}, {"durata_s": 0}, {"estompare": 95}, {"text": "x" * 41},
     {"anual": False, "de_la": "2026-05-01", "pana_la": "2026-04-01"}, {"nume": "  "}],
)
def test_tema_invalida_e_refuzata(client, gresit):
    assert client.post(ADMIN, json=_tema(**gresit)).status_code == 422


@pytest.mark.parametrize("gresit", ["javascript:alert(1)", "https://", "ftp://x.ro/a", "https://ex ample.ro", "localhost"])
def test_link_invalid_e_refuzat(client, gresit):
    assert client.post(ADMIN, json=_tema(link=gresit)).status_code == 422


def test_link_pe_footer_ajunge_pe_site_iar_pe_fundal_e_ignorat(client):
    t = _creeaza(client, link="cid.galantom.ro")
    assert t["link"] == "https://cid.galantom.ro"
    zi = client.get(f"{ADMIN}/calendar?data=2026-12-20").json()
    assert zi["footer"]["link"] == "https://cid.galantom.ro"
    f = _creeaza(client, zona="fundal", cheie_predefinita="zapada", miscare="model", link="https://cid.galantom.ro")
    assert f["link"] is None


def test_imagine_inexistenta_e_refuzata(client):
    assert client.post(ADMIN, json=_tema(sursa="imagine", id_fisier=999)).status_code == 422


def test_tema_inexistenta(client):
    assert client.put(f"{ADMIN}/999", json=_tema()).status_code == 404
    assert client.delete(f"{ADMIN}/999").status_code == 404


def test_stergerea_unei_teme(client):
    t = _creeaza(client)
    assert client.delete(f"{ADMIN}/{t['id']}").status_code == 200
    assert client.get(ADMIN).json()["teme"] == []


# ------------------------------------------------------------ fișierele


@pytest.mark.parametrize(("fmt", "mime"), [("PNG", "image/png"), ("GIF", "image/gif"), ("WEBP", "image/webp")])
def test_imaginile_acceptate_si_servite(client, fmt, mime):
    continut = _imagine(fmt)
    r = _incarca(client, continut, nume=f"x.{fmt.lower()}", tip="application/octet-stream")
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["tip_mime"] == mime and (f["latime"], f["inaltime"]) == (32, 16) and f["marime"] == len(continut)
    _ca(client, None)  # imaginile temelor sunt publice
    s = client.get(f["url"])
    assert s.status_code == 200 and s.content == continut
    assert s.headers["content-type"] == mime
    assert s.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in s.headers["content-security-policy"]
    assert "immutable" in s.headers["cache-control"]


@pytest.mark.parametrize(
    "continut",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"<html><script>alert(1)</script></html>",
        b"\x89PNG\r\n\x1a\nnu chiar",
        b"",
    ],
)
def test_doar_png_gif_webp_adevarate(client, continut):
    # numele și tipul declarat mint: contează doar conținutul
    assert _incarca(client, continut, nume="sanie.png", tip="image/png").status_code == 422


def test_fisier_prea_mare(client, monkeypatch):
    import sys

    monkeypatch.setattr(sys.modules["app.admin.interfata"], "MARIME_MAX", 100)
    assert _incarca(client, _imagine("PNG", (64, 64)) + b"\0" * 200).status_code == 413


def test_acelasi_fisier_de_doua_ori_e_acelasi_rand(client):
    a = _incarca(client, _imagine("PNG")).json()
    b = _incarca(client, _imagine("PNG"), nume="alt-nume.png").json()
    assert a["id"] == b["id"]
    assert len(client.get(ADMIN).json()["fisiere"]) == 1


def test_fisierul_folosit_nu_se_sterge(client):
    f = _incarca(client, _imagine("GIF")).json()
    t = _creeaza(client, sursa="imagine", id_fisier=f["id"], cheie_predefinita=None)
    assert client.delete(f"{ADMIN}/fisiere/{f['id']}").status_code == 409
    client.delete(f"{ADMIN}/{t['id']}")
    assert client.delete(f"{ADMIN}/fisiere/{f['id']}").status_code == 200
    assert client.get(f["url"]).status_code == 404


def test_tema_cu_imagine_trimite_adresa_imaginii(client):
    f = _incarca(client, _imagine("PNG")).json()
    _creeaza(client, sursa="imagine", id_fisier=f["id"], cheie_predefinita=None, miscare="balans")
    t = _pe_data(client, "2026-12-15")["footer"]
    assert t["imagine"] == {"url": f["url"], "latime": 32, "inaltime": 16}


# ------------------------------------------------------------ după review


def test_oprirea_si_pornirea_nu_schimba_cine_castiga_la_egalitate(client):
    a = _creeaza(client, nume="Veche", de_la="2026-12-10", pana_la="2026-12-20")
    _creeaza(client, nume="Nouă", de_la="2026-12-11", pana_la="2026-12-21")
    assert _pe_data(client, "2026-12-15")["footer"]["nume"] == "Nouă"
    corp = _tema(nume="Veche", de_la="2026-12-10", pana_la="2026-12-20")
    client.put(f"{ADMIN}/{a['id']}", json={**corp, "activa": False})
    client.put(f"{ADMIN}/{a['id']}", json={**corp, "activa": True})
    assert _pe_data(client, "2026-12-15")["footer"]["nume"] == "Nouă"
    # o editare adevărată o face pe cea veche „cea mai recentă”
    client.put(f"{ADMIN}/{a['id']}", json={**corp, "durata_s": 30})
    assert _pe_data(client, "2026-12-15")["footer"]["nume"] == "Veche"


def test_imagine_prea_mare_ca_dimensiuni_sau_cu_prea_multe_cadre(client):
    assert _incarca(client, _imagine("PNG", (2049, 10))).status_code == 422
    buf = io.BytesIO()
    # cadre diferite (altfel Pillow le comasează într-unul)
    cadre = [Image.new("RGB", (4, 4), (i % 256, (i * 7) % 256, 0)) for i in range(301)]
    cadre[0].save(buf, format="GIF", save_all=True, append_images=cadre[1:])
    r = _incarca(client, buf.getvalue(), nume="lung.gif", tip="image/gif")
    assert r.status_code == 422 and "cadre" in r.json()["detail"]


def test_spatiul_total_pentru_imagini_e_limitat(client, monkeypatch):
    import sys

    mod = sys.modules["app.admin.interfata"]
    mic = len(_imagine("PNG"))
    monkeypatch.setattr(mod, "SPATIU_TOTAL", mic + 10)
    assert _incarca(client, _imagine("PNG")).status_code == 201
    r = _incarca(client, _imagine("GIF"))
    assert r.status_code == 413 and "plin" in r.json()["detail"]


def test_numele_fisierului_fara_cale_si_caractere_de_control():
    import sys

    curat = sys.modules["app.admin.interfata"]._nume_curat
    assert curat("sa\x00nie\x1b\n.png") == "sanie.png"
    assert curat("C:\\poze\\../sanie.gif") == "sanie.gif"
    assert curat("\x00\x01") == "imagine" and curat(None) == "imagine"


def test_imaginea_publica_are_etag_si_raspunde_304(client):
    f = _incarca(client, _imagine("PNG")).json()
    _ca(client, None)
    r = client.get(f["url"])
    assert r.headers["etag"] and r.headers["cross-origin-resource-policy"] == "same-origin"
    assert r.headers["content-disposition"].startswith("inline")
    r2 = client.get(f["url"], headers={"If-None-Match": r.headers["etag"]})
    assert r2.status_code == 304 and r2.content == b""


def test_lista_nu_incarca_continutul_imaginilor(client, db):
    from sqlalchemy import inspect as sa_inspect

    from app.db.models import FisierInterfata

    assert sa_inspect(FisierInterfata).attrs["date"].deferred  # type: ignore[attr-defined]


def test_29_februarie_anual(client):
    _creeaza(client, nume="Ziua bisectă", de_la="2028-02-29", pana_la="2028-02-29")
    assert _pe_data(client, "2032-02-29")["footer"]["nume"] == "Ziua bisectă"
    assert _pe_data(client, "2027-02-28")["footer"] is None


def test_fundalurile_anotimpurilor(client):
    # ninsoarea există deja: nu se dublează
    _creeaza(client, nume="Ninsoare", zona="fundal", de_la="2026-12-01", pana_la="2027-02-28",
             cheie_predefinita="zapada", miscare="model")
    r = client.post(f"{ADMIN}/anotimpuri")
    assert r.status_code == 201, r.text
    assert sorted(t["cheie_predefinita"] for t in r.json()["adaugate"]) == ["frunze", "licurici", "petale"]
    pe_zile = {zi: _pe_data(client, zi)["fundal"]["cheie_predefinita"] for zi in
               ("2027-03-01", "2027-05-31", "2027-06-15", "2027-08-31", "2027-09-01", "2027-11-30", "2027-12-25")}
    assert pe_zile == {"2027-03-01": "petale", "2027-05-31": "petale", "2027-06-15": "licurici",
                       "2027-08-31": "licurici", "2027-09-01": "frunze", "2027-11-30": "frunze",
                       "2027-12-25": "zapada"}
    assert _pe_data(client, "2027-01-10")["footer"] is None  # doar fundalul
    # a doua oară nu mai adaugă nimic
    assert client.post(f"{ADMIN}/anotimpuri").json() == {"adaugate": []}


def test_iarna_din_anotimpuri_tine_si_29_februarie(client):
    client.post(f"{ADMIN}/anotimpuri")
    assert _pe_data(client, "2028-02-29")["fundal"]["cheie_predefinita"] == "zapada"
    assert _pe_data(client, "2028-03-01")["fundal"]["cheie_predefinita"] == "petale"
