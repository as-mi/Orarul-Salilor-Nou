"""Tutoriatele: citite odată cu orarul, verificate în coadă, aplicate, văzute de studenți."""
from __future__ import annotations

import json

from sqlalchemy import func, select

from app.citire_web.tutoriate import materie_si_sala, parse_titlu_tutoriat
from app.db.models import Sala, Tutoriat

from .test_citire_web import _citire, _rand

URL_T = "https://bit.ly/tutoriate"
TITLU = "Tutoriat (INFO seriile 13, 14)"


def _tut(**v):
    baza = dict(fel="tutoriat", formatiune=TITLU, profesor="", tip="", materie="ProgAlgo", sala="S.211",
                pagina="tutoriate/pagina_001.png")
    return _rand(**{**baza, **v})


# ---------------------------------------------------------------- citirea


def test_titlurile_paginilor_de_tutoriate():
    t = parse_titlu_tutoriat("Tutoriat (MATE seria 10)")
    assert (t.specializare, t.serii) == ("MATE", ("10",))
    t = parse_titlu_tutoriat("Tutoriat (lNFO serile 13,14, 15)")  # I citit l, „serile”
    assert (t.specializare, t.serii, t.text) == ("INFO", ("13", "14", "15"), "13,14,15")
    assert parse_titlu_tutoriat("Tutoriat (Mate-lnfo seria 21)").specializare == "MATE-INFO"
    assert parse_titlu_tutoriat("INFO Grupa 133") is None


def test_celula_e_materie_si_sala_dupa_forma():
    assert materie_si_sala(["Algebra liniara", "Amf.5O1"]) == ("Algebra liniara", "Amf.501")
    assert materie_si_sala(["Analiza matematica S-214"]) == ("Analiza matematica", "S.214")
    assert materie_si_sala(["CalcNumlnfo"], "L-506") == ("CalcNumInfo", "L.506")


# ---------------------------------------------------------------- aplicarea


def _citire_cu_tutoriate(db, *randuri):
    c = _citire(db, [
        _rand(formatiune="INFO Grupa 144"),
        _rand(formatiune="INFO Grupa 151", zi="Marti", sala="Amf.503"),
        *randuri,
    ])
    c.url_tutoriate = URL_T
    c.sali_tabel = json.dumps([["Amf.501", 122], ["S.211", 30], ["L.414 Robotica", None]])
    db.commit()
    return c


def test_tutoriatele_nu_intra_in_orar_ci_in_tutoriat(client, db):
    c = _citire_cu_tutoriate(db, _tut(), _tut(zi="Joi", ore="14-16", materie="Analiza", sala="Amf.501"))
    baza = f"/api/admin/citire-web/{c.id_citire}"

    p = client.post(f"{baza}/previzualizare").json()
    assert p["activitati"] == 2  # doar orele grupelor
    assert p["tutoriate"]["de_aplicat"] == 2 and p["sali_tabel"] == 3

    rez = client.post(f"{baza}/aplica").json()
    assert rez["rezultat"]["ore_inserate"] == 2 and rez["tutoriate_aplicate"] == 2
    db.expire_all()
    t = db.scalars(select(Tutoriat).order_by(Tutoriat.zi_saptamana)).all()
    assert [(x.zi_saptamana, x.materie, x.specializare, x.serii) for x in t] == [
        ("Joi", "Analiza", "INFO", "13,14"),
        ("Luni", "ProgAlgo", "INFO", "13,14"),
    ]
    # a doua aplicare înlocuiește, nu dublează
    client.post(f"{baza}/aplica")
    assert db.scalar(select(func.count()).select_from(Tutoriat)) == 2


def test_tabelul_salilor_completeaza_locurile(client, db):
    c = _citire_cu_tutoriate(db)
    rez = client.post(f"/api/admin/citire-web/{c.id_citire}/aplica").json()
    assert rez["locuri"]["completate"] == 2
    db.expire_all()
    locuri = {s.nume: s.nr_locuri for s in db.scalars(select(Sala))}
    assert locuri["Amf.501"] == 122 and locuri["S.211"] == 30
    # din tabel, fără nicio oră: tot sală a facultății, liberă tot semestrul
    assert "L.414 Robotica" in locuri and locuri["L.414 Robotica"] is None


def test_locurile_puse_de_mana_raman(client, db):
    db.add(Sala(nume="Amf.501", slug="amf-501", tip="fizica", nr_locuri=150))
    db.commit()
    c = _citire_cu_tutoriate(db)
    assert client.post(f"/api/admin/citire-web/{c.id_citire}/aplica").json()["locuri"]["completate"] == 1
    db.expire_all()
    assert db.scalar(select(Sala.nr_locuri).where(Sala.nume == "Amf.501")) == 150


def test_titlul_neinteles_nu_se_aplica(client, db):
    c = _citire_cu_tutoriate(db, _tut(formatiune="Tutoriat ???", nesigure="materie"))
    baza = f"/api/admin/citire-web/{c.id_citire}"
    p = client.post(f"{baza}/previzualizare").json()
    assert p["tutoriate"]["de_aplicat"] == 0
    assert "nu spune specializarea" in p["tutoriate"]["avertismente"][0]
    coada = client.get(f"{baza}/coada").json()["pagini"]
    assert any(x["fel"] == "tutoriat" for x in coada)  # nesigure: apar în coadă, separat


def test_pornirea_accepta_linkul_tutoriatelor_optional(client):
    cerere = {"an": "2026-2027", "semestru": 1, "url_grupe": "https://bit.ly/g", "url_profesori": "https://bit.ly/p"}
    assert client.post("/api/admin/citire-web", json={**cerere, "url_tutoriate": "https://rau.ro"}).status_code == 422
    r = client.post("/api/admin/citire-web", json={**cerere, "url_tutoriate": URL_T}).json()
    assert r["url_tutoriate"] == URL_T and len(r["etape"]) == 5


# ---------------------------------------------------------------- studenții


def test_studentii_vad_tutoriatele_specializarii_si_anului_lor(client, db):
    c = _citire_cu_tutoriate(
        db,
        _tut(),
        _tut(formatiune="Tutoriat (INFO seriile 23, 24)", materie="ProgFunc", zi="Joi"),
        _rand(formatiune="MATE Grupa 101", zi="Miercuri", sala="Amf.501"),
        _rand(formatiune="INFO Grupa 241", zi="Vineri", sala="Amf.501"),
    )
    client.post(f"/api/admin/citire-web/{c.id_citire}/aplica")

    a144 = client.get("/api/orar/grupa/grupa-144").json()["activitati"]
    tut = [a for a in a144 if a["pentru_tip"] == "tutoriat"]
    assert len(tut) == 1 and tut[0]["materie"] == "ProgAlgo" and tut[0]["id"] < 0
    assert tut[0]["pentru"] == "Tutoriat INFO seriile 13, 14"

    def tutoriate(grupa: str) -> list[str]:
        a = client.get(f"/api/orar/grupa/{grupa}").json()["activitati"]
        assert a
        return [x["materie"] for x in a if x["pentru_tip"] == "tutoriat"]

    # seria 15 nu e în titlu, dar e tot INFO anul 1: merg pe specializare și an, nu doar pe serii
    assert tutoriate("grupa-151") == ["ProgAlgo"]
    assert tutoriate("grupa-241") == ["ProgFunc"]  # anul 2: doar al anului lui
    assert tutoriate("grupa-101") == []  # altă specializare

    sala = client.get("/api/orar/sala/s-211").json()["activitati"]
    assert any(a["pentru_tip"] == "tutoriat" for a in sala)

    lista = client.get("/api/orar/tutoriate").json()["tutoriate"]
    assert [a["materie"] for a in lista] == ["ProgAlgo", "ProgFunc"]


def test_tutoriatul_ocupa_sala(client, db):
    c = _citire_cu_tutoriate(db, _tut())  # luni 10-12, S.211
    client.post(f"/api/admin/citire-web/{c.id_citire}/aplica")
    luni = "2026-10-05"
    libere = client.get(f"/api/orar/sali-libere?data={luni}&de_la=10:00&pana_la=11:00").json()["libere"]
    assert "S.211" not in [s["nume"] for s in libere]
    libere = client.get(f"/api/orar/sali-libere?data={luni}&de_la=12:00&pana_la=14:00").json()["libere"]
    assert "S.211" in [s["nume"] for s in libere]


def test_sectiunea_optionalului_ajunge_pe_orar(client, db):
    c = _citire(db, [_rand(formatiune="INFO Grupa 144", sectiune="sgr_11", tip="Lab", sala="L.508")])
    assert client.post(f"/api/admin/citire-web/{c.id_citire}/aplica").status_code == 200
    a = client.get("/api/orar/grupa/grupa-144").json()["activitati"]
    assert [x["sectiune"] for x in a] == ["sgr_11"]
