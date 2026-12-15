"""Sesizările: oricine semnalează o problemă de sub un orar; cine are permisiunea `sesizari` le tratează."""
from __future__ import annotations

import pytest
from app.auth import COOKIE_NAME
from app.db.models import Ora, Sesizare, User
from sqlalchemy import select

from .test_orar_public import _incarca

URL = "/api/sesizari"


@pytest.fixture(autouse=True)
def _fara_limite_vechi():
    """Limitarea pe IP ține minte trimiterile în proces: fiecare test pornește curat."""
    from app.public import sesizari

    sesizari.uita_trimiterile()
    yield
    sesizari.uita_trimiterile()


@pytest.fixture
def orar(client):
    _incarca(client)
    grupa = client.get("/api/orar/grupa/grupa-141").json()["activitati"]
    sala = client.get("/api/orar/sala/amf-501").json()["activitati"]
    client.cookies.clear()  # trimiterea e publică
    return {"grupa": grupa, "sala": sala}


@pytest.fixture
def admin_cookie(fa_cookie):
    return fa_cookie(True, sub="adm", nume="Admin", realm=["cddd"])


def _ca(client, cookie: str | None) -> None:
    client.cookies.clear()
    if cookie:
        client.cookies.set(COOKIE_NAME, cookie)


def _trimite(client, **campuri):
    corp = {"pagina": "grupa/grupa-141", "mesaj": "laboratorul s-a mutat în L.410", **campuri}
    return client.post(URL, json=corp)


# ------------------------------------------------------------ trimiterea


def test_vizitatorul_trimite_o_sesizare_despre_o_activitate(client, db, orar):
    bd = next(a for a in orar["grupa"] if a["materie"] == "BD")
    r = _trimite(client, id_ora=bd["id"], contact="ana@exemplu.ro")
    assert r.status_code == 201, r.text
    s = db.scalar(select(Sesizare))
    assert s.stare == "noua" and s.pagina == "grupa/grupa-141" and s.id_ora == bd["id"]
    assert "BD" in s.activitate and "Marti" in s.activitate and "18:00" in s.activitate
    assert s.contact == "ana@exemplu.ro" and s.id_user is None


def test_activitatea_altui_orar_e_ignorata(client, db, orar):
    pe_sala = {a["id"] for a in orar["sala"]}
    din_grupa = next(a["id"] for a in orar["grupa"] if a["id"] not in pe_sala)
    _trimite(client, pagina="sala/amf-501", id_ora=din_grupa)
    s = db.scalar(select(Sesizare))
    assert s.id_ora is None and s.activitate is None


def test_sesizarea_merge_pe_sala_si_pe_profesor(client, orar):
    assert _trimite(client, pagina="sala/amf-501").status_code == 201
    assert _trimite(client, pagina="profesor/stan-f").status_code == 201


@pytest.mark.parametrize(
    "pagina",
    ["grupa/nu-exista", "admin/x", "https://evil.example/grupa/141", "grupa", "grupa/grupa-141/../x", ""],
)
def test_pagina_trebuie_sa_fie_un_orar_existent(client, orar, pagina):
    assert _trimite(client, pagina=pagina).status_code == 422


@pytest.mark.parametrize("mesaj", ["", "    ", "abc", "x" * 1001])
def test_mesajul_are_intre_5_si_1000_de_caractere(client, orar, mesaj):
    assert _trimite(client, mesaj=mesaj).status_code == 422


def test_contactul_prea_lung_e_refuzat(client, orar):
    assert _trimite(client, contact="a" * 181).status_code == 422


def test_capcana_pentru_roboti_nu_salveaza_nimic(client, db, orar):
    r = _trimite(client, website="http://spam.example")
    assert r.status_code == 201  # robotul crede că a mers
    assert db.scalar(select(Sesizare)) is None


def test_cel_mult_cinci_sesizari_la_zece_minute(client, orar):
    for _ in range(5):
        assert _trimite(client).status_code == 201
    r = _trimite(client)
    assert r.status_code == 429 and "câteva minute" in r.json()["detail"]


def test_contul_conectat_e_tinut_minte_iar_contactul_nu(client, db, orar, fa_cookie):
    _ca(client, fa_cookie(False, sub="ana", nume="Ana", email="ana@asmi.ro"))
    assert _trimite(client, contact="altcineva@x.ro").status_code == 201
    s = db.scalar(select(Sesizare))
    u = db.scalar(select(User).where(User.sso_sub == "ana"))
    assert s.id_user == u.id and s.contact is None


def test_descrierea_ramane_dupa_reincarcarea_orarului(client, db, orar):
    bd = next(a for a in orar["grupa"] if a["materie"] == "BD")
    _trimite(client, id_ora=bd["id"])
    db.delete(db.get(Ora, bd["id"]))
    db.commit()
    db.expire_all()
    s = db.scalar(select(Sesizare))
    assert s.id_ora is None and "BD" in s.activitate


# ------------------------------------------------------------ tratarea


def test_fara_permisiune_nu_vezi_sesizarile(client, orar, cookie_student, fa_cookie):
    _ca(client, None)
    assert client.get("/api/admin/sesizari").status_code == 401
    _ca(client, cookie_student)
    assert client.get("/api/admin/sesizari").status_code == 403
    _ca(client, fa_cookie(False, sub="s", client=["structura"]))
    assert client.get("/api/admin/sesizari").status_code == 403


def test_cine_are_sesizari_le_vede_si_le_trateaza(client, orar, fa_cookie):
    _trimite(client, mesaj="prima sesizare, cea mai veche")
    _trimite(client, pagina="sala/amf-501", mesaj="a doua sesizare")
    _ca(client, fa_cookie(False, sub="sec", nume="Secretara", realm=["secretar"]))

    lista = client.get("/api/admin/sesizari").json()
    assert lista["nr_noi"] == 2
    assert [s["mesaj"] for s in lista["sesizari"]] == ["prima sesizare, cea mai veche", "a doua sesizare"]
    prima = lista["sesizari"][0]

    r = client.put(f"/api/admin/sesizari/{prima['id']}", json={"stare": "rezolvata", "nota": "corectat"})
    assert r.status_code == 200
    s = r.json()
    assert s["stare"] == "rezolvata" and s["tratata_de"] == "Secretara" and s["tratata_la"] and s["nota"] == "corectat"

    noi = client.get("/api/admin/sesizari").json()
    assert noi["nr_noi"] == 1 and [x["mesaj"] for x in noi["sesizari"]] == ["a doua sesizare"]
    toate = client.get("/api/admin/sesizari", params={"arata": "toate"}).json()["sesizari"]
    # cele noi întâi, apoi cele tratate
    assert [x["stare"] for x in toate] == ["noua", "rezolvata"]


def test_redeschiderea_sterge_cine_a_tratat(client, orar, admin_cookie):
    _trimite(client)
    _ca(client, admin_cookie)
    sid = client.get("/api/admin/sesizari").json()["sesizari"][0]["id"]
    client.put(f"/api/admin/sesizari/{sid}", json={"stare": "respinsa"})
    s = client.put(f"/api/admin/sesizari/{sid}", json={"stare": "noua"}).json()
    assert s["stare"] == "noua" and s["tratata_de"] is None and s["tratata_la"] is None


def test_stare_invalida_si_sesizare_inexistenta(client, orar, admin_cookie):
    _trimite(client)
    _ca(client, admin_cookie)
    sid = client.get("/api/admin/sesizari").json()["sesizari"][0]["id"]
    assert client.put(f"/api/admin/sesizari/{sid}", json={"stare": "stearsa"}).status_code == 422
    assert client.put("/api/admin/sesizari/999", json={"stare": "rezolvata"}).status_code == 404


def test_overview_numara_sesizarile_noi(client, orar, admin_cookie):
    _trimite(client)
    _ca(client, admin_cookie)
    assert client.get("/api/admin/overview").json()["numere"]["sesizari_noi"] == 1


# ------------------------------------------------------------ după review


def _cerere(peer: str, xff: str | None = None):
    from starlette.requests import Request

    antete = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "client": (peer, 1234), "headers": antete})


def test_x_forwarded_for_conteaza_doar_de_la_proxy_de_incredere(monkeypatch):
    from app.public import sesizari

    monkeypatch.setattr(sesizari, "_proxy_de_incredere", lambda: {"172.18.0.5"})
    # de la oricine altcineva (și de la poarta Docker când se intră direct pe port) antetul e ignorat
    assert sesizari._client(_cerere("172.18.0.1", "1.2.3.4")) == "172.18.0.1"
    assert sesizari._client(_cerere("8.8.8.8", "1.2.3.4")) == "8.8.8.8"
    # de la proxy: ultima intrare, adăugată de proxy; ce a scris clientul înainte nu contează
    assert sesizari._client(_cerere("172.18.0.5", "9.9.9.9, 5.6.7.8")) == "5.6.7.8"
    assert sesizari._client(_cerere("172.18.0.5")) == "172.18.0.5"


def test_un_antet_falsificat_nu_ocoleste_limita(client, orar):
    for _ in range(5):
        assert _trimite(client).status_code == 201
    r = client.post(URL, json={"pagina": "grupa/grupa-141", "mesaj": "încă una, alt IP"},
                    headers={"X-Forwarded-For": "1.2.3.99"})
    assert r.status_code == 429


def test_incercarile_gresite_consuma_si_ele_din_limita(client, orar):
    for _ in range(5):
        assert _trimite(client, pagina="grupa/nu-exista").status_code == 422
    assert _trimite(client).status_code == 429


def test_limita_globala_si_numarul_de_clienti_tinuti_minte(monkeypatch):
    from app.public import sesizari

    monkeypatch.setattr(sesizari, "LIMITA_GLOBALA", 3)
    assert not any(sesizari._prea_multe(f"ip-{i}") for i in range(3))
    assert sesizari._prea_multe("ip-nou")  # peste limita tuturor la un loc
    sesizari.uita_trimiterile()
    monkeypatch.setattr(sesizari, "LIMITA_GLOBALA", 10_000)
    monkeypatch.setattr(sesizari, "MAX_CLIENTI", 2)
    assert not sesizari._prea_multe("a") and not sesizari._prea_multe("b")
    assert sesizari._prea_multe("c")  # tabela plină de clienți activi: refuz, nu creștere


def test_cele_tratate_apar_de_la_cea_mai_recenta(client, orar, admin_cookie):
    for m in ("prima tratată", "a doua tratată", "rămâne nouă"):
        _trimite(client, mesaj=m)
    _ca(client, admin_cookie)
    ids = [s["id"] for s in client.get("/api/admin/sesizari").json()["sesizari"]]
    for sid in ids[:2]:
        client.put(f"/api/admin/sesizari/{sid}", json={"stare": "rezolvata"})
    toate = client.get("/api/admin/sesizari", params={"arata": "toate"}).json()["sesizari"]
    assert [s["mesaj"] for s in toate] == ["rămâne nouă", "a doua tratată", "prima tratată"]


def test_nota_ramane_daca_nu_e_trimisa_si_se_sterge_cu_text_gol(client, orar, admin_cookie):
    _trimite(client)
    _ca(client, admin_cookie)
    sid = client.get("/api/admin/sesizari").json()["sesizari"][0]["id"]
    assert client.put(f"/api/admin/sesizari/{sid}", json={"stare": "rezolvata", "nota": " mutat "}).json()["nota"] == "mutat"
    assert client.put(f"/api/admin/sesizari/{sid}", json={"stare": "noua"}).json()["nota"] == "mutat"
    assert client.put(f"/api/admin/sesizari/{sid}", json={"stare": "noua", "nota": "  "}).json()["nota"] is None


def test_emailul_celui_care_trimite_doar_pentru_cine_gestioneaza_conturi(client, orar, fa_cookie, admin_cookie):
    _ca(client, fa_cookie(False, sub="ana", nume="Ana", email="ana@asmi.ro"))
    _trimite(client)
    _ca(client, fa_cookie(False, sub="sec", nume="Secretara", client=["sesizari"]))
    s = client.get("/api/admin/sesizari").json()["sesizari"][0]
    assert s["trimisa_de"] == {"nume": "Ana", "email": None}
    _ca(client, admin_cookie)
    assert client.get("/api/admin/sesizari").json()["sesizari"][0]["trimisa_de"]["email"] == "ana@asmi.ro"
