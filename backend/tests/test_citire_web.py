"""Citirea de pe site: zona de lucru, coada de verificare și importul prin calea CSV."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pytest
from sqlalchemy import select

from app.auth import COOKIE_NAME
from app.citire_web.csv_din_citire import csv_din_randuri
from app.citire_web.linkuri import valideaza_link
from app.citire_web.profesori import IndexProfesori, _cheie, aplica_pe_randuri
from app.citire_web.worker import randuri_din_pagina
from app.db.models import CitireRand, CitireWeb, SursaOrar
from app.importuri.csv_orar import construieste_plan

URL_G = "https://bit.ly/grupe"
URL_P = "https://bit.ly/profesori"


def _rand(**v) -> CitireRand:
    baza = dict(
        formatiune="INFO Grupa 144", zi="Luni", ore="10-12", profesor="Stamate D", materie="Geom&AlgLin",
        tip="curs", frecventa="", saptamani="", semigrupa="", sala="Amf.501", incredere=0.98,
        nesigure="", bbox="10,10,60,40", pagina="grupe/pagina_001.png", confirmat=False, omis=False,
    )
    return CitireRand(**{**baza, **v})


def _citire(db, randuri: list[CitireRand], stare: str = "gata") -> CitireWeb:
    c = CitireWeb(
        an_univ="2026-2027", semestru=1, url_grupe=URL_G, url_profesori=URL_P, stare=stare,
        creat_la=datetime(2026, 11, 22, 10, 0),
    )
    db.add(c)
    db.flush()
    for r in randuri:
        r.id_citire = c.id_citire
    db.add_all(randuri)
    db.commit()
    return c


# ---------------------------------------------------------------- CSV și import


def test_randurile_devin_un_csv_valid():
    text, fara = csv_din_randuri(
        [_rand(), _rand(zi="Marti", ore="18-20", materie="BD", tip="Lab", semigrupa="Gr_1", sala="L.410")]
    )
    assert fara == 0
    assert text.splitlines()[0] == "formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,sectiune,tinte"
    plan = construieste_plan(text)
    assert plan.valid and len(plan.activitati) == 2


def test_fara_materie_si_omise_raman_pe_dinafara():
    text, fara = csv_din_randuri([_rand(), _rand(materie="", ore="12-14"), _rand(omis=True, ore="14-16")])
    assert fara == 1
    assert len(text.splitlines()) == 2


# ---------------------------------------------------------------- orarul profesorilor


@dataclass
class _R:
    zi: str = "Luni"
    ore: str = "10-12"
    sala: str = "Amf.501"
    materie: str = "Geom&AlgLin"
    frecventa: str = ""
    saptamani: str = ""
    profesor: str = "Stamate D"
    nesigure: str = ""
    extra: list = field(default_factory=list)


def _index(*nume: str) -> IndexProfesori:
    ix = IndexProfesori(nume=list(nume))
    ix.pe_slot[_cheie("Luni", 10, 12, "Amf.501", "Geom&AlgLin")] = set(nume)
    return ix


def test_prescurtarea_devine_numele_intreg():
    r = _R()
    rap = aplica_pe_randuri([r], _index("Stamate Dan"))
    assert r.profesor == "Stamate Dan" and rap.confirmate == 1 and rap.extinse == 1


def test_profesorul_nesigur_se_completeaza_din_a_doua_sursa():
    r = _R(profesor="St4mate", nesigure="profesor,sala")
    rap = aplica_pe_randuri([r], _index("Stamate Dan"))
    # sala face parte din cheia potrivirii, deci e confirmată și ea
    assert r.profesor == "Stamate Dan" and r.nesigure == "" and rap.completate == 1


def test_materia_confirmata_de_a_doua_sursa_nu_mai_e_nesigura():
    """Grupele și profesorii, citite independent, au aceeași materie în aceeași sală și oră."""
    r = _R(nesigure="materie")
    rap = aplica_pe_randuri([r], _index("Stamate Dan"))
    assert r.nesigure == "" and rap.materii_confirmate == 1
    assert any("confirmată" in linie for linie in rap.ca_text())


def test_fara_pereche_materia_ramane_nesigura():
    r = _R(nesigure="materie", ore="8-10")
    aplica_pe_randuri([r], _index("Stamate Dan"))
    assert r.nesigure == "materie"


def test_fiecare_nume_se_intregeste_separat():
    """Un nume fără pagină în orarul profesorilor nu-i mai ține pe loc pe ceilalți din celulă."""
    r = _R(profesor="Stamate D / Extern X")
    aplica_pe_randuri([r], _index("Stamate Dan"))
    assert r.profesor == "Stamate Dan / Extern X"


def test_sursele_se_leaga_peste_confuziile_i_l():
    r = _R(materie="Geom&AIgLin", nesigure="materie")  # I citit în loc de l
    rap = aplica_pe_randuri([r], _index("Stamate Dan"))
    assert rap.confirmate == 1 and r.nesigure == ""


def test_prescurtarea_ambigua_ramane():
    r = _R(profesor="Popescu A", materie="Alt", ore="8-10")
    rap = aplica_pe_randuri([r], _index("Popescu Ana", "Popescu Adrian"))
    assert r.profesor == "Popescu A" and rap.ambigue and rap.fara_pereche == 1


# ---------------------------------------------------------------- worker


@dataclass
class _Activitate:
    zi: str = "Luni"
    ore: str = "10-12"
    profesor: str = "Stamate D"
    materie: str = "Geom&AlgLin"
    tip: str = "curs"
    frecventa: str = ""
    saptamani: str = ""
    semigrupa: str = ""
    sala: str = "Amf.501"
    sectiune: str = ""
    incredere: float = 0.6
    nesigure: list = field(default_factory=lambda: ["materie"])
    bbox: tuple = (1, 2, 3, 4)


@dataclass
class _Pagina:
    titlu: str
    activitati: list


def test_titlul_paginii_se_repara_si_devine_formatiune():
    [r] = randuri_din_pagina(_Pagina("Optionale an Ill - MATE (1)", [_Activitate()]), "grupe/p.png")
    assert r.formatiune == "Optionale an III - MATE (1)"
    assert (r.nesigure, r.bbox, r.pagina) == ("materie", "1,2,3,4", "grupe/p.png")


# ---------------------------------------------------------------- API


def test_linkurile_acceptate_sunt_doar_drive_si_bitly():
    assert valideaza_link("https://bit.ly/x") is None
    assert valideaza_link("https://drive.google.com/file/d/abc") is None
    assert valideaza_link("http://bit.ly/x")
    assert valideaza_link("https://exemplu.ro/x")
    assert valideaza_link("https://user:p@bit.ly/x")


def test_acces_doar_pentru_admin(client, cookie_student):
    client.cookies.clear()
    assert client.get("/api/admin/citire-web").status_code == 401
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.post("/api/admin/citire-web", json={}).status_code == 403


def test_pornirea_valideaza_si_nu_dubleaza(client):
    cerere = {"an": "2026-2027", "semestru": 1, "url_grupe": URL_G, "url_profesori": URL_P}
    assert client.post("/api/admin/citire-web", json={**cerere, "an": "2026"}).status_code == 422
    assert client.post("/api/admin/citire-web", json={**cerere, "url_grupe": "https://rau.ro/x"}).status_code == 422
    r = client.post("/api/admin/citire-web", json=cerere)
    assert r.status_code == 200 and r.json()["stare"] == "asteapta"
    assert client.post("/api/admin/citire-web", json=cerere).status_code == 409
    # cât timp nu s-a terminat, nu se poate importa
    assert client.post(f"/api/admin/citire-web/{r.json()['id']}/previzualizare").status_code == 409


def test_coada_corectura_si_importul(client, db):
    c = _citire(db, [
        _rand(),
        _rand(zi="Marti", ore="18-20", materie="", incredere=0.4, nesigure="materie"),
        _rand(zi="Joi", ore="8-10", materie="StructDate", incredere=0.5),
    ])
    baza = f"/api/admin/citire-web/{c.id_citire}"
    s = client.get(baza).json()
    assert (s["randuri"], s["de_verificat"]) == (3, 2)

    coada = client.get(f"{baza}/coada").json()["pagini"]
    randuri = coada[0]["randuri"]
    assert [x["zi"] for x in randuri] == ["Marti", "Joi"]

    p = client.post(f"{baza}/previzualizare").json()
    assert p["valid"] and p["activitati"] == 2
    assert "fără materie" in p["avertismente"][0]["mesaj"]

    corectat = client.put(f"{baza}/rand/{randuri[0]['id']}", json={"materie": " BD "}).json()
    assert corectat["materie"] == "BD" and corectat["confirmat"] and corectat["nesigure"] == []
    client.put(f"{baza}/rand/{randuri[1]['id']}", json={"omis": True})
    assert client.get(baza).json()["de_verificat"] == 0

    assert "BD" in client.get(f"{baza}/export.csv").text
    rez = client.post(f"{baza}/aplica")
    assert rez.status_code == 200 and rez.json()["rezultat"]["ore_inserate"] == 2
    db.expire_all()
    sursa = db.scalar(select(SursaOrar).where(SursaOrar.fel == "web"))
    assert sursa is not None and sursa.url.startswith(URL_G)


def test_decupajul_vine_din_captura(client, db, tmp_path, monkeypatch):
    from PIL import Image

    from app.citire_web import worker

    monkeypatch.setattr(worker, "DIRECTOR", tmp_path)
    c = _citire(db, [_rand()])
    (tmp_path / str(c.id_citire) / "grupe").mkdir(parents=True)
    Image.new("RGB", (200, 100), "white").save(tmp_path / str(c.id_citire) / "grupe" / "pagina_001.png")
    rid = db.scalar(select(CitireRand.id_rand))
    r = client.get(f"/api/admin/citire-web/{c.id_citire}/decupaj/{rid}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


@pytest.mark.parametrize("pagina", ["../../etc/passwd", "/etc/passwd"])
def test_decupajul_nu_iese_din_directorul_citirii(client, db, tmp_path, monkeypatch, pagina):
    from app.citire_web import worker

    monkeypatch.setattr(worker, "DIRECTOR", tmp_path)
    c = _citire(db, [_rand(pagina=pagina)])
    rid = db.scalar(select(CitireRand.id_rand))
    assert client.get(f"/api/admin/citire-web/{c.id_citire}/decupaj/{rid}").status_code == 404


# ---------------------------------------------------------------- progresul detaliat


def test_jurnalul_tine_etapa_pasul_si_ora_fiecarui_mesaj():
    from app.citire_web.worker import ETAPE, LINII_JURNAL, Jurnal

    scrise: list[dict] = []
    j = Jurnal(lambda **v: scrise.append(v))
    j.incepe(1)
    j("pagina 3 din 40 capturată", 3, 40)
    j("atenție: ceva")  # fără pas: rămâne cel de dinainte
    assert scrise[0]["progres"] == f"etapa 1 din {len(ETAPE)}: {ETAPE[0]}"
    assert (scrise[-1]["etapa"], scrise[-1]["pas"], scrise[-1]["total"]) == (1, 3, 40)
    linii = scrise[-1]["jurnal"].split("\n")
    assert len(linii) == 3 and linii[1].endswith("pagina 3 din 40 capturată")
    assert linii[1][2] == ":" and linii[1][5] == ":"  # HH:MM:SS în față

    j.incepe(2)  # o etapă nouă pornește de la zero
    assert (scrise[-1]["etapa"], scrise[-1]["pas"], scrise[-1]["total"]) == (2, None, None)

    for i in range(LINII_JURNAL + 50):
        j(f"m{i}")
    assert len(scrise[-1]["jurnal"].split("\n")) == LINII_JURNAL
    assert scrise[-1]["jurnal"].endswith(f"m{LINII_JURNAL + 49}")


def test_api_arata_progresul_si_jurnalul_doar_unde_trebuie(client, db):
    c = _citire(db, [], stare="ruleaza")
    c.etapa, c.pas, c.total, c.jurnal = 3, 12, 40, "10:00:00 a\n10:00:05 b"
    c.inceput_la = datetime(2026, 12, 16, 10, 0, 0)
    terminata = _citire(db, [_rand()], stare="gata")
    terminata.jurnal = "09:00:00 vechi"
    db.commit()

    lista = {x["id"]: x for x in client.get("/api/admin/citire-web").json()}
    x = lista[c.id_citire]
    assert (x["etapa"], x["pas"], x["total"], x["jurnal"]) == (3, 12, 40, ["10:00:00 a", "10:00:05 b"])
    assert len(x["etape"]) == 4 and x["inceput_la"] == "2026-12-16T10:00:00"
    # lista nu cară jurnalul citirilor terminate; detaliul îl are
    assert lista[terminata.id_citire]["jurnal"] == []
    assert client.get(f"/api/admin/citire-web/{terminata.id_citire}").json()["jurnal"] == ["09:00:00 vechi"]


def test_duratele_le_calculeaza_serverul(client, db):
    from datetime import timedelta

    acum = datetime.now().replace(microsecond=0)
    c = _citire(db, [], stare="ruleaza")
    c.inceput_la = acum - timedelta(minutes=3)
    c.jurnal = f"{(acum - timedelta(seconds=70)):%H:%M:%S} a\n{(acum - timedelta(seconds=20)):%H:%M:%S} b"
    gata = _citire(db, [], stare="gata")
    gata.inceput_la, gata.terminat_la = acum - timedelta(minutes=10), acum - timedelta(minutes=4)
    db.commit()
    x = client.get(f"/api/admin/citire-web/{c.id_citire}").json()
    assert 180 <= x["durata_s"] <= 185 and 20 <= x["ultimul_pas_s"] <= 25
    y = client.get(f"/api/admin/citire-web/{gata.id_citire}").json()
    assert y["durata_s"] == 360 and y["ultimul_pas_s"] is None
