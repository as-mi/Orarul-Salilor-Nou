"""Memoria corecturilor: citirea învață din corecturile făcute înainte de import."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.auth import COOKIE_NAME
from app.citire_web.memorie import Memorie, Observatie, Tinta, aplica_memoria, relevanta
from app.db.models import CitireRand, CitireWeb, CorecturaOcr


def _rand(**v) -> CitireRand:
    baza = dict(
        formatiune="INFO Grupa 144", zi="Luni", ore="10-12", profesor="Stamate D", materie="Geom&AlgLin",
        tip="curs", frecventa="", saptamani="", semigrupa="", sala="Amf.501", sectiune="", incredere=0.98,
        nesigure="", invatate="", bbox="10,10,60,40", pagina="grupe/pagina_001.png", confirmat=False, omis=False,
    )
    return CitireRand(**{**baza, **v})


def _citire(db, randuri: list[CitireRand]) -> CitireWeb:
    """O citire terminată, cu rândurile trecute prin memorie ca în worker."""
    acum = datetime.now()
    aplica_memoria(randuri, Memorie.din_baza(db, Tinta("2026-2027", 1, acum)))
    c = CitireWeb(
        an_univ="2026-2027", semestru=1, url_grupe="https://bit.ly/grupe", url_profesori="https://bit.ly/profesori",
        stare="gata", creat_la=acum,
    )
    db.add(c)
    db.flush()
    for r in randuri:
        r.id_citire = c.id_citire
    db.add_all(randuri)
    db.commit()
    return c


# ---------------------------------------------------------------- algoritmul


def _memorie(*inregistrari) -> Memorie:
    return Memorie(inregistrari)


def test_o_corectura_vazuta_o_data_se_propune_dar_ramane_de_verificat():
    m = _memorie(("profesor", "Mcovei B", "Macovei Bogdan", "", 1, 1))
    p = m.propune("profesor", " Mcovei  B ")
    assert p and p.corect == "Macovei Bogdan" and not p.sigur
    assert m.propune("profesor", "Altcineva") is None
    assert m.propune("sala", "Mcovei B") is None  # pe câmpul ei


def test_repetata_sau_in_doua_citiri_devine_sigura():
    assert _memorie(("sala", "Amf.5O1", "Amf.501", "", 3, 1)).propune("sala", "Amf.5O1").sigur
    doua = _memorie(("sala", "Amf.5O1", "Amf.501", "", 1, 1), ("sala", "Amf.5O1", "Amf.501", "", 1, 2))
    assert doua.propune("sala", "Amf.5O1").sigur


def test_contradictiile_opresc_propunerea():
    # 2 la 2: nicio variantă nu e destul de clară
    m = _memorie(("materie", "BD", "BD1", "", 2, 1), ("materie", "BD", "BD2", "", 2, 2))
    assert m.propune("materie", "BD") is None
    # 3 la 1: se propune, dar 75% nu ajunge pentru „sigur”
    m = _memorie(("materie", "BD", "BD1", "", 3, 1), ("materie", "BD", "BD2", "", 1, 2))
    p = m.propune("materie", "BD")
    assert p and p.corect == "BD1" and not p.sigur


def test_profesorul_se_invata_pe_materie():
    m = _memorie(
        ("profesor", "Popescu A", "Popescu Adrian", "BD", 3, 1),
        ("profesor", "Popescu A", "Popescu Ana", "Algebra", 3, 1),
    )
    assert m.propune("profesor", "Popescu A", "BD").corect == "Popescu Adrian"
    assert m.propune("profesor", "Popescu A", "Algebra").corect == "Popescu Ana"
    # la o materie nouă, cele două se contrazic: nimic
    assert m.propune("profesor", "Popescu A", "Geometrie") is None


def test_aplicarea_pastreaza_ce_s_a_citit_si_marcheaza_campurile():
    m = _memorie(
        ("sala", "Amf.5O1", "Amf.501", "", 3, 1),  # sigură
        ("profesor", "Mcovei B", "Macovei Bogdan", "Geom&AlgLin", 1, 1),  # văzută o dată
        ("materie", "Geom&AlgLin", "Geom&AlgLin", "", 2, 2), ("materie", "Geom&AlgLin", "Geom&AlgLin", "", 1, 1),
    )
    r = _rand(sala="Amf.5O1", profesor="Mcovei B", nesigure="sala,materie")
    st = aplica_memoria([r], m)
    assert (r.sala, r.profesor) == ("Amf.501", "Macovei Bogdan")
    # sala sigură iese din nesigure, profesorul văzut o dată intră, materia e confirmată
    assert set(r.nesigure.split(",")) == {"profesor"}
    assert set(r.invatate.split(",")) == {"sala", "profesor", "materie"}
    assert (st.corectate, st.sigure, st.confirmate, st.randuri) == (2, 1, 1, 1)
    citit = json.loads(r.citit)
    assert (citit["sala"], citit["profesor"], citit["nesigure"]) == ("Amf.5O1", "Mcovei B", ["sala", "materie"])


# ---------------------------------------------------------------- ponderarea în timp

ACUM = datetime(2027, 3, 1, 12, 0)
TINTA = Tinta("2026-2027", 2, ACUM)


def _obs(corect: str, nr: int = 1, an: str = "2026-2027", sem: int = 2, zile: float = 0, citire: int = 1,
         camp: str = "materie", citit: str = "BD") -> Observatie:
    return Observatie(camp, citit, corect, "", nr, citire, an, sem, ACUM - timedelta(days=zile))


def test_relevanta_scade_exponential_si_cu_perioada():
    assert relevanta(_obs("x"), TINTA) == 1.0  # aceeași perioadă, chiar acum
    assert relevanta(_obs("x", sem=1), TINTA) == 0.5  # același an, alt semestru
    assert relevanta(_obs("x", an="2025-2026"), TINTA) == 0.25  # alt an
    # timpul de înjumătățire: un an
    assert abs(relevanta(_obs("x", zile=365), TINTA) - 0.5) < 1e-9
    assert abs(relevanta(_obs("x", zile=730), TINTA) - 0.25) < 1e-9
    # ierarhia, la aceeași vechime: semestrul > anul > alt an
    v = [relevanta(_obs("x", an=an, sem=sem, zile=100), TINTA) for an, sem in
         (("2026-2027", 2), ("2026-2027", 1), ("2025-2026", 2))]
    assert v[0] > v[1] > v[2]


def test_corectura_recenta_bate_mai_multe_vechi():
    # de 3 ori acum doi ani, în alt an; o dată acum, în semestrul ăsta
    m = Memorie([_obs("BD-vechi", nr=3, an="2024-2025", zile=730, citire=1), _obs("BD-nou", citire=2)], TINTA)
    p = m.propune("materie", "BD")
    assert p.corect == "BD-nou" and not p.sigur  # fără ponderare ar fi câștigat „BD-vechi” (3 la 1)
    assert p.cota > 0.8


def test_la_egalitate_castiga_perioada_mai_apropiata():
    acelasi_semestru = Memorie([_obs("A", citire=1), _obs("B", an="2025-2026", citire=2)], TINTA)
    assert acelasi_semestru.propune("materie", "BD").corect == "A"
    acelasi_an = Memorie([_obs("A", sem=1, citire=1), _obs("B", an="2025-2026", citire=2)], TINTA)
    assert acelasi_an.propune("materie", "BD").corect == "A"


def test_siguranta_cere_dovezi_recente_din_aceeasi_perioada():
    # de 3 ori în semestrul ăsta: sigur
    assert Memorie([_obs("BD1", nr=3)], TINTA).propune("materie", "BD").sigur
    # de 3 ori anul trecut: se propune, dar e de verificat
    p = Memorie([_obs("BD1", nr=3, an="2025-2026", zile=365)], TINTA).propune("materie", "BD")
    assert p and p.corect == "BD1" and not p.sigur
    # foarte veche și din altă perioadă: nu mai propune nimic
    assert Memorie([_obs("BD1", an="2022-2023", zile=4 * 365)], TINTA).propune("materie", "BD") is None


# ---------------------------------------------------------------- de la coadă la import și înapoi


def test_importul_invata_si_citirea_urmatoare_corecteaza_singura(client, db):
    c = _citire(db, [
        _rand(),
        _rand(zi="Marti", ore="18-20", sala="Amf.5O1", nesigure="sala", incredere=0.5),
        _rand(zi="Joi", ore="8-10", materie="StructDate", profesor="Mcovei B", nesigure="profesor", incredere=0.6),
        _rand(zi="Vineri", ore="8-10", materie="Gunoi", incredere=0.2),
    ])
    baza = f"/api/admin/citire-web/{c.id_citire}"
    coada = client.get(f"{baza}/coada").json()["pagini"][0]["randuri"]
    ids = {x["zi"]: x["id"] for x in coada}
    client.put(f"{baza}/rand/{ids['Marti']}", json={"sala": "Amf.501"})
    client.put(f"{baza}/rand/{ids['Joi']}", json={"profesor": "Macovei Bogdan"})
    client.put(f"{baza}/rand/{ids['Vineri']}", json={"materie": "AltaMaterie", "omis": True})  # omisă: nu se învață

    rez = client.post(f"{baza}/aplica").json()
    assert rez["invatate"] == 2
    assert client.post(f"{baza}/aplica").json()["invatate"] == 2  # al doilea „Aplică” nu numără de două ori
    assert db.scalar(select(func.sum(CorecturaOcr.nr))) == 2

    mem = client.get("/api/admin/citire-web-memorie").json()
    assert {(x["camp"], x["citit"], x["corect"]) for x in mem["corecturi"]} == {
        ("sala", "Amf.5O1", "Amf.501"), ("profesor", "Mcovei B", "Macovei Bogdan"),
    }
    assert mem["tinta"] == {"an": "2026-2027", "semestru": 1}
    sala = next(x for x in mem["corecturi"] if x["camp"] == "sala")
    assert sala["perioade"] == ["2026-2027 · sem. 1"] and 0.99 <= sala["greutate"] <= 1.0

    # citirea următoare: aceleași greșeli ies corectate, precompletate (văzute o singură dată)
    c2 = _citire(db, [
        _rand(zi="Marti", ore="18-20", sala="Amf.5O1", nesigure="sala"),
        _rand(zi="Joi", ore="8-10", materie="StructDate", profesor="Mcovei B", nesigure="profesor"),
    ])
    randuri = client.get(f"/api/admin/citire-web/{c2.id_citire}/coada").json()["pagini"][0]["randuri"]
    pe_zi = {x["zi"]: x for x in randuri}
    assert pe_zi["Marti"]["sala"] == "Amf.501" and pe_zi["Marti"]["invatate"] == ["sala"]
    assert pe_zi["Joi"]["profesor"] == "Macovei Bogdan" and "profesor" in pe_zi["Joi"]["nesigure"]

    # importată și ea, corectura apare în a doua citire: de acum e sigură
    client.post(f"/api/admin/citire-web/{c2.id_citire}/confirma-toate")
    client.post(f"/api/admin/citire-web/{c2.id_citire}/aplica")
    db.expire_all()
    r = _rand(sala="Amf.5O1", nesigure="sala")
    aplica_memoria([r], Memorie.din_baza(db, Tinta("2026-2027", 1, datetime.now())))
    assert r.sala == "Amf.501" and r.nesigure == ""

    # o corectură greșită se uită
    assert client.post(
        "/api/admin/citire-web-memorie/uita", json={"camp": "sala", "citit": "Amf.5O1", "corect": "Amf.501"}
    ).json()["sterse"] == 2
    assert client.post(
        "/api/admin/citire-web-memorie/uita", json={"camp": "sala", "citit": "Amf.5O1", "corect": "Amf.501"}
    ).status_code == 404


def test_memoria_e_doar_pentru_cine_importa(client, cookie_student):
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.get("/api/admin/citire-web-memorie").status_code in (401, 403)
