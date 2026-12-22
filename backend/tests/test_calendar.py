"""Calendarul ASMI (vizibilitate pe grupuri) și sălile blocate / rezervate."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time

import pytest
from sqlalchemy import func, select

from app.auth import COOKIE_NAME, _payload, _serializer
from app.config import load_config
from app.db.models import Grupa, Perioada, RezervareSala, Sala, User
from app.domain.calendar import Profil, Public, rezervare_acopera, se_suprapun, vede

AN = "2026-2027"
MARTI = date(2026, 11, 24)  # marți


# ---------------------------------------------------------------- reguli pure

@dataclass
class R:
    data: date
    ora_inceput: time
    ora_sfarsit: time
    repeta_pana: date | None = None


def test_rezervare_pe_o_data():
    r = R(MARTI, time(18), time(20))
    assert rezervare_acopera(r, MARTI, time(19), time(21))
    assert not rezervare_acopera(r, MARTI, time(20), time(21))  # se termină la 20
    assert not rezervare_acopera(r, date(2026, 12, 1), time(18), time(20))


def test_rezervare_saptamanala():
    r = R(MARTI, time(18), time(20), repeta_pana=date(2026, 12, 15))
    assert rezervare_acopera(r, date(2026, 12, 8), time(18), time(19))  # tot marți
    assert not rezervare_acopera(r, date(2026, 12, 9), time(18), time(19))  # miercuri
    assert not rezervare_acopera(r, date(2026, 12, 22), time(18), time(19))  # după repeta_pana
    assert not rezervare_acopera(r, date(2026, 11, 17), time(18), time(19))  # înainte de început


def test_suprapuneri():
    sapt = R(MARTI, time(18), time(20), repeta_pana=date(2026, 12, 15))
    assert se_suprapun(sapt, R(date(2026, 12, 1), time(19), time(21)))
    assert not se_suprapun(sapt, R(date(2026, 12, 2), time(19), time(21)))
    assert not se_suprapun(sapt, R(date(2026, 12, 1), time(20), time(21)))
    assert se_suprapun(sapt, R(date(2026, 12, 8), time(10), time(19), repeta_pana=date(2027, 1, 5)))


def test_vizibilitate():
    an1 = Profil(logat=True, student=True, nivel="licenta", an_studiu=1)
    terminal = Profil(logat=True, student=True, nivel="licenta", an_studiu=3, terminal=True)
    voluntar = Profil(logat=True, roluri=frozenset({"asmi-member"}))
    assert vede(True, [], Profil())
    assert not vede(False, [Public("conectati")], Profil())
    assert vede(False, [Public("conectati")], voluntar)
    assert vede(False, [Public("an", "licenta:1")], an1)
    assert not vede(False, [Public("an", "licenta:1")], terminal)
    assert not vede(False, [Public("an", "master:1")], an1)
    assert vede(False, [Public("terminal")], terminal) and not vede(False, [Public("terminal")], an1)
    assert vede(False, [Public("rol", "asmi-member")], voluntar) and not vede(False, [Public("rol", "decanat")], voluntar)
    assert vede(False, [Public("rol", "decanat")], Profil(logat=True, admin=True))


def test_publicul_studenti_cu_filtre():
    cti1 = Profil(logat=True, student=True, nivel="licenta", an_studiu=1, specializare="CTI")
    info3 = Profil(logat=True, student=True, nivel="licenta", an_studiu=3, terminal=True, specializare="INFO")
    fara_grupa = Profil(logat=True, student=True)
    profesor = Profil(logat=True, roluri=frozenset({"student"}))
    toti = [Public("studenti")]
    assert all(vede(False, toti, p) for p in (cti1, info3, fara_grupa))
    assert not vede(False, toti, profesor)

    # ani cu SAU, specializări cu SAU, între ele ȘI
    cti_an1_sau_2 = [Public("an", "licenta:1"), Public("an", "licenta:2"), Public("spec", "CTI")]
    assert vede(False, cti_an1_sau_2, cti1)
    assert not vede(False, cti_an1_sau_2, info3)
    assert not vede(False, cti_an1_sau_2, fara_grupa)  # filtrele cer grupa din „Orarul meu”
    assert vede(False, [Public("spec", "CTI"), Public("spec", "INFO")], info3)
    assert vede(False, [Public("terminal"), Public("spec", "INFO")], info3)
    assert not vede(False, [Public("terminal"), Public("spec", "CTI")], info3)

    # publicurile diferite se adună: studenții filtrați SAU voluntarii
    voluntar = Profil(logat=True, roluri=frozenset({"voluntar"}))
    assert vede(False, [Public("spec", "CTI"), Public("rol", "voluntar")], voluntar)
    assert not vede(False, [Public("studenti")], Profil())


# ---------------------------------------------------------------- API

def _cookie(sub: str, roluri: list[str] | None = None, admin: bool = False) -> str:
    user = {"sub": sub, "nume": sub, "email": f"{sub}@asmi.ro", "roluri_realm": roluri or [],
            "roluri_client": [], "e_admin": admin, "id_token": None}
    return _serializer(load_config().secret).dumps(_payload(user))


@pytest.fixture
def date_baza(db):
    db.add(Perioada(an_univ=AN, semestru=1, implicita=True))
    for nume, an in (("Grupa 141", 1), ("Grupa 241", 2), ("Grupa 341", 3)):
        db.add(Grupa(nume=nume, an_universitar=AN, tip="grupa", slug=nume.lower().replace(" ", "-"),
                     specializare="INFO", an_studiu=an))
    db.add_all([Sala(nume="S.101", slug="s-101", tip="fizica"), Sala(nume="S.102", slug="s-102", tip="fizica")])
    db.commit()
    return db


def _student(db, sub: str, grupa_slug: str) -> None:
    g = db.scalar(select(Grupa).where(Grupa.slug == grupa_slug))
    db.add(User(nume=sub, email=f"{sub}@asmi.ro", sso_sub=sub, id_grupa=g.id_grupa))
    db.commit()


def _libere(client, zi: date, de: str, pana: str) -> set[str]:
    r = client.get("/api/orar/sali-libere", params={"data": zi.isoformat(), "de_la": de, "pana_la": pana})
    assert r.status_code == 200, r.text
    return {s["nume"] for s in r.json()["libere"]}


def _id_sala(db, nume: str) -> int:
    return db.scalar(select(Sala.id_sala).where(Sala.nume == nume))


def test_admin_doar_pentru_admini(client, cookie_student, date_baza):
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.get("/api/admin/sali-admin").status_code == 403
    assert client.post("/api/admin/calendar", json={}).status_code == 403
    client.cookies.clear()
    assert client.get("/api/admin/calendar/optiuni").status_code == 401


def test_blocare_si_rezervari_scot_sala_din_libere(client, date_baza):
    s101, s102 = _id_sala(date_baza, "S.101"), _id_sala(date_baza, "S.102")
    assert {"S.101", "S.102"} <= _libere(client, MARTI, "18:00", "19:00")

    assert client.put(f"/api/admin/sali-admin/{s102}/blocata", json={"blocata": True}).json()["blocata"]
    assert "S.102" not in _libere(client, date(2027, 3, 2), "08:00", "09:00")

    body = {"id_sala": s101, "data": MARTI.isoformat(), "ora_inceput": "18:00", "ora_sfarsit": "20:00",
            "repeta_pana": "2026-12-15", "motiv": "Ședință ASMI"}
    r = client.post("/api/admin/sali-admin/rezervari", json=body)
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    assert "S.101" not in _libere(client, date(2026, 12, 8), "19:00", "20:00")
    assert "S.101" in _libere(client, date(2026, 12, 8), "20:00", "21:00")
    assert "S.101" in _libere(client, date(2026, 12, 9), "19:00", "20:00")  # miercuri

    # o a doua rezervare peste prima: 409, apoi acceptată cu `forteaza`
    peste = {**body, "repeta_pana": None, "data": "2026-12-01", "ora_inceput": "19:00", "ora_sfarsit": "21:00"}
    assert client.post("/api/admin/sali-admin/rezervari", json=peste).status_code == 409
    assert client.post("/api/admin/sali-admin/rezervari", json={**peste, "forteaza": True}).status_code == 200

    gresit = {**body, "ora_inceput": "20:00", "ora_sfarsit": "18:00"}
    assert client.post("/api/admin/sali-admin/rezervari", json=gresit).status_code == 422

    lista = client.get("/api/admin/sali-admin").json()
    assert len(lista["rezervari"]) == 2 and next(s for s in lista["sali"] if s["nume"] == "S.102")["blocata"]
    assert client.delete(f"/api/admin/sali-admin/rezervari/{rid}").json() == {"ok": True}


def _eveniment(**kw):
    return {"titlu": "Eveniment", "inceput": "2026-11-26T18:00", "sfarsit": "2026-11-26T20:00", **kw}


def test_eveniment_cu_sala_rezerva_si_elibereaza(client, date_baza):
    s101 = _id_sala(date_baza, "S.101")
    r = client.post("/api/admin/calendar", json=_eveniment(titlu="Seară de jocuri", id_sala=s101))
    assert r.status_code == 200, r.text
    ev = r.json()
    assert ev["sala"]["nume"] == "S.101" and ev["loc"] is None
    joi = date(2026, 11, 26)
    assert "S.101" not in _libere(client, joi, "19:00", "20:00")

    # pe mai multe zile nu se poate rezerva o sală
    lung = _eveniment(id_sala=s101, sfarsit="2026-11-28T20:00")
    assert client.put(f"/api/admin/calendar/{ev['id']}", json=lung).status_code == 422

    # fără sală: rezervarea dispare
    client.put(f"/api/admin/calendar/{ev['id']}", json=_eveniment(titlu="Seară de jocuri", loc="Cafeneaua"))
    assert "S.101" in _libere(client, joi, "19:00", "20:00")

    client.put(f"/api/admin/calendar/{ev['id']}", json=_eveniment(id_sala=s101))
    assert client.delete(f"/api/admin/calendar/{ev['id']}").json() == {"ok": True}
    assert date_baza.scalar(select(func.count()).select_from(RezervareSala)) == 0
    assert "S.101" in _libere(client, joi, "19:00", "20:00")


def test_calendar_public_pe_grupuri(client, date_baza):
    client.post("/api/admin/calendar", json=_eveniment(titlu="Balul bobocilor"))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Pentru anul 1", public=False, publicuri=[{"tip": "an", "valoare": "licenta:1"}]))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Pentru absolvenți", public=False, publicuri=[{"tip": "terminal"}]))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Ședință voluntari", public=False, publicuri=[{"tip": "rol", "valoare": "asmi-member"}]))
    fara_grup = client.post("/api/admin/calendar", json=_eveniment(public=False, publicuri=[]))
    assert fara_grup.status_code == 422

    def titluri(cookie: str | None) -> set[str]:
        client.cookies.clear()
        if cookie:
            client.cookies.set(COOKIE_NAME, cookie)
        r = client.get("/api/calendar", params={"luna": "2026-11"})
        assert r.status_code == 200, r.text
        return {e["titlu"] for e in r.json()["evenimente"]}

    _student(date_baza, "boboc", "grupa-141")
    _student(date_baza, "absolvent", "grupa-341")
    assert titluri(None) == {"Balul bobocilor"}
    assert titluri(_cookie("boboc")) == {"Balul bobocilor", "Pentru anul 1"}
    assert titluri(_cookie("absolvent")) == {"Balul bobocilor", "Pentru absolvenți"}
    assert titluri(_cookie("fara-grupa", ["asmi-member"])) == {"Balul bobocilor", "Ședință voluntari"}
    assert len(titluri(_cookie("sef", admin=True))) == 4

    grila = client.get("/api/calendar", params={"luna": "2026-11"}).json()
    assert grila["start"] == "2026-10-26" and grila["sfarsit"] == "2026-12-06" and len(grila["saptamani"]) == 6
    assert client.get("/api/calendar", params={"luna": "2026-13"}).status_code == 422


def test_cauta_sali_libere_pentru_rezervare(client, date_baza):
    s101 = _id_sala(date_baza, "S.101")
    client.post("/api/admin/sali-admin/rezervari", json={
        "id_sala": s101, "data": "2026-12-01", "ora_inceput": "18:00", "ora_sfarsit": "20:00", "motiv": "Ședință"})

    def libere(**kw) -> dict[str, bool]:
        params = {"data": "2026-11-24", "ora_inceput": "19:00", "ora_sfarsit": "20:00", **kw}
        r = client.get("/api/admin/sali-admin/libere", params=params)
        assert r.status_code == 200, r.text
        return {s["nume"]: s["libera"] for s in r.json()["sali"]}

    assert libere() == {"S.101": True, "S.102": True}
    # săptămânal din 24.11 se ciocnește cu rezervarea de marți 01.12
    assert libere(repeta_pana="2026-12-15") == {"S.101": False, "S.102": True}
    assert libere(data="2026-12-01") == {"S.101": False, "S.102": True}
    assert client.get("/api/admin/sali-admin/libere", params={
        "data": "2026-12-01", "ora_inceput": "20:00", "ora_sfarsit": "19:00"}).status_code == 422


def test_rezervare_vizibila_in_calendar_si_pe_sala(client, date_baza):
    s101 = _id_sala(date_baza, "S.101")
    baza = {"id_sala": s101, "data": "2026-11-24", "ora_inceput": "18:00", "ora_sfarsit": "20:00",
            "repeta_pana": "2026-12-08"}
    r = client.post("/api/admin/sali-admin/rezervari", json={
        **baza, "motiv": "Training anul 1", "in_calendar": True, "in_orar_sala": True,
        "public": False, "publicuri": [{"tip": "an", "valoare": "licenta:1"}]})
    assert r.status_code == 200, r.text
    assert r.json()["publicuri"][0]["eticheta"] == "Licență anul 1"
    client.post("/api/admin/sali-admin/rezervari", json={
        **baza, "id_sala": _id_sala(date_baza, "S.102"), "motiv": "Ascunsă"})
    privat_fara_grup = {**baza, "data": "2027-01-05", "repeta_pana": None, "public": False, "publicuri": []}
    assert client.post("/api/admin/sali-admin/rezervari", json=privat_fara_grup).status_code == 422

    _student(date_baza, "boboc", "grupa-141")
    _student(date_baza, "absolvent", "grupa-341")

    def vede(cookie: str | None) -> tuple[list[str], list[str]]:
        client.cookies.clear()
        if cookie:
            client.cookies.set(COOKIE_NAME, cookie)
        cal = client.get("/api/calendar", params={"luna": "2026-11"}).json()["evenimente"]
        sala = client.get("/api/orar/sala/s-101")
        assert sala.status_code == 200, sala.text
        return [e["inceput"] for e in cal], [x["motiv"] for x in sala.json()["rezervari"]]

    assert vede(None) == ([], [])
    assert vede(_cookie("absolvent")) == ([], [])
    # grila lui noiembrie ține până duminică 06.12: marțile 24.11 și 01.12
    cal, sala = vede(_cookie("boboc"))
    assert cal == ["2026-11-24T18:00", "2026-12-01T18:00"] and sala == ["Training anul 1"]



def test_eveniment_pentru_voluntarii_din_sso(client, date_baza):
    """Rolul de realm `voluntar` (orice email @asmi.ro verificat) e un public al calendarului."""
    roluri = client.get("/api/admin/calendar/optiuni").json()["roluri"]
    assert {"valoare": "voluntar", "eticheta": "Voluntari ASMI"} in roluri
    r = client.post("/api/admin/calendar", json=_eveniment(
        titlu="Training voluntari", public=False, publicuri=[{"tip": "rol", "valoare": "voluntar"}]))
    assert r.status_code == 200, r.text

    def titluri(cookie: str) -> set[str]:
        client.cookies.set(COOKIE_NAME, cookie)
        return {e["titlu"] for e in client.get("/api/calendar", params={"luna": "2026-11"}).json()["evenimente"]}

    assert "Training voluntari" in titluri(_cookie("ana", ["student", "voluntar"]))
    assert "Training voluntari" not in titluri(_cookie("ion", ["student"]))


def test_loc_online_extern_si_linkuri(client, date_baza):
    r = client.post("/api/admin/calendar", json=_eveniment(
        titlu="Workshop online", tip_loc="online", loc="Google Meet", link_loc="meet.google.com/abc-defg-hij",
        link="https://asmi.ro/workshop"))
    assert r.status_code == 200, r.text
    e = r.json()
    assert (e["tip_loc"], e["loc"], e["link_loc"], e["link"]) == (
        "online", "Google Meet", "https://meet.google.com/abc-defg-hij", "https://asmi.ro/workshop")

    r = client.post("/api/admin/calendar", json=_eveniment(
        titlu="Bowling", tip_loc="extern", loc="Bowling Mall Vitan", link_loc="https://maps.app.goo.gl/xyz"))
    assert r.json()["tip_loc"] == "extern" and r.json()["loc"] == "Bowling Mall Vitan"

    # sala rezervată: locul și linkul de loc nu se păstrează
    s101 = _id_sala(date_baza, "S.101")
    r = client.post("/api/admin/calendar", json=_eveniment(titlu="În sală", tip_loc="sala", id_sala=s101, loc="x", link_loc="https://x.ro"))
    assert (r.json()["tip_loc"], r.json()["loc"], r.json()["link_loc"], r.json()["sala"]["nume"]) == ("sala", None, None, "S.101")

    assert client.post("/api/admin/calendar", json=_eveniment(tip_loc="extern")).status_code == 422
    assert client.post("/api/admin/calendar", json=_eveniment(tip_loc="sala")).status_code == 422
    assert client.post("/api/admin/calendar", json=_eveniment(link="javascript:alert(1)")).status_code == 422
    assert client.post("/api/admin/calendar", json=_eveniment(link="ftp://x.ro")).status_code == 422
    assert client.post("/api/admin/calendar", json=_eveniment(tip_loc="pe-luna")).status_code == 422
    # compatibil: un loc scris fără tip e „altă locație”
    assert client.post("/api/admin/calendar", json=_eveniment(loc="Curtea facultății")).json()["tip_loc"] == "extern"


def test_optiuni_si_acoperire(client, date_baza):
    o = client.get("/api/admin/calendar/optiuni").json()
    assert o["specializari"] == [{"valoare": "INFO", "eticheta": "INFO"}]
    assert set(o["tipuri_loc"]) == {"sala", "online", "extern"}
    assert {"valoare": "cddd", "eticheta": "CDDD"} in o["roluri"]

    _student(date_baza, "boboc", "grupa-141")
    _student(date_baza, "absolvent", "grupa-341")
    date_baza.add(User(nume="vol", email="vol@asmi.ro", sso_sub="vol", roluri_sso='{"realm": ["student", "voluntar"], "client": []}'))
    date_baza.add(User(nume="prof", email="prof@x.ro", sso_sub="prof", rol="profesor", roluri_sso='{"realm": ["student"], "client": []}'))
    date_baza.commit()

    def cati(public: bool, publicuri: list[dict]) -> dict:
        r = client.post("/api/admin/calendar/acoperire", json={"public": public, "publicuri": publicuri})
        assert r.status_code == 200, r.text
        return r.json()

    assert cati(True, [])["conturi"] == cati(True, [])["total"] == 4
    assert cati(False, [{"tip": "studenti"}])["conturi"] == 3  # nu și profesorul
    an1 = cati(False, [{"tip": "an", "valoare": "licenta:1"}, {"tip": "spec", "valoare": "INFO"}])
    assert (an1["conturi"], an1["fara_grupa"]) == (1, 1)  # voluntarul n-are grupă
    assert cati(False, [{"tip": "rol", "valoare": "voluntar"}])["conturi"] == 1
    assert cati(False, [{"tip": "terminal"}, {"tip": "rol", "valoare": "voluntar"}])["conturi"] == 2
    assert client.post("/api/admin/calendar/acoperire", json={"public": False, "publicuri": []}).status_code == 422


def test_studentii_filtrati_pe_specializare_in_calendar(client, date_baza):
    client.post("/api/admin/calendar", json=_eveniment(
        titlu="Pentru INFO 1", public=False, publicuri=[{"tip": "an", "valoare": "licenta:1"}, {"tip": "spec", "valoare": "INFO"}]))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Pentru CTI", public=False, publicuri=[{"tip": "spec", "valoare": "CTI"}]))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Pentru studenți", public=False, publicuri=[{"tip": "studenti"}]))

    def titluri(cookie: str) -> set[str]:
        client.cookies.set(COOKIE_NAME, cookie)
        return {e["titlu"] for e in client.get("/api/calendar", params={"luna": "2026-11"}).json()["evenimente"]}

    _student(date_baza, "boboc", "grupa-141")
    assert titluri(_cookie("boboc")) == {"Pentru INFO 1", "Pentru studenți"}
    assert titluri(_cookie("nou", ["student"])) == {"Pentru studenți"}
    assert titluri(_cookie("extern")) == set()


def test_sugestii_titlu_copiaza_ultimul_eveniment(client, date_baza):
    """Completarea titlului: ultimul eveniment cu acel titlu, cu tot ce are, fără diacritice."""
    client.post("/api/admin/calendar", json=_eveniment(titlu="SmartHack 2025", inceput="2025-11-14T10:00", sfarsit="2025-11-16T18:00"))
    client.post("/api/admin/calendar", json=_eveniment(
        titlu="SmartHack 2026", descriere="Hackathonul ASMI", inceput="2026-11-13T10:00", sfarsit="2026-11-15T18:00",
        tip_loc="extern", loc="Hub", link="https://smarthack.ro", public=False,
        publicuri=[{"tip": "rol", "valoare": "voluntar"}, {"tip": "an", "valoare": "licenta:1"}]))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Pregătire smarthack"))
    client.post("/api/admin/calendar", json=_eveniment(titlu="Ședință CDDD"))

    s = client.get("/api/admin/calendar/sugestii", params={"q": "smart"}).json()
    # întâi cele care încep cu textul, cel mai recent primul; apoi cele care îl conțin
    assert [x["titlu"] for x in s] == ["SmartHack 2026", "SmartHack 2025", "Pregătire smarthack"]
    e = s[0]
    assert (e["descriere"], e["inceput"], e["sfarsit"], e["loc"], e["link"], e["public"]) == (
        "Hackathonul ASMI", "2026-11-13T10:00", "2026-11-15T18:00", "Hub", "https://smarthack.ro", False)
    assert {(p["tip"], p["valoare"]) for p in e["publicuri"]} == {("rol", "voluntar"), ("an", "licenta:1")}

    assert [x["titlu"] for x in client.get("/api/admin/calendar/sugestii", params={"q": "sedinta"}).json()] == ["Ședință CDDD"]
    assert client.get("/api/admin/calendar/sugestii", params={"q": "s"}).json() == []
    client.cookies.set(COOKIE_NAME, _cookie("ion", ["student"]))
    assert client.get("/api/admin/calendar/sugestii", params={"q": "smart"}).status_code in (401, 403)


def test_doar_ora_de_inceput(client, date_baza):
    """Un eveniment poate avea doar ora de început; cu o sală rezervată trebuie și ora de final."""
    r = client.post("/api/admin/calendar", json=_eveniment(titlu="Seară de boardgames", sfarsit="2026-11-26T18:00", fara_sfarsit=True))
    assert r.status_code == 200, r.text
    e = r.json()
    assert (e["inceput"], e["sfarsit"], e["fara_sfarsit"]) == ("2026-11-26T18:00", "2026-11-26T18:00", True)
    assert any(x["titlu"] == "Seară de boardgames" for x in client.get("/api/calendar", params={"luna": "2026-11"}).json()["evenimente"])
    # fără „fara_sfarsit”, sfârșitul egal cu începutul e tot o greșeală
    assert client.post("/api/admin/calendar", json=_eveniment(sfarsit="2026-11-26T18:00")).status_code == 422
    cu_sala = _eveniment(fara_sfarsit=True, id_sala=_id_sala(date_baza, "S.101"))
    assert client.post("/api/admin/calendar", json=cu_sala).status_code == 422
    # exportul .ics îl acceptă (DTEND = DTSTART)
    ics = client.post("/api/export/calendar-asmi/fisier", json={"varianta": "public"})
    assert ics.status_code == 200 and "Seară de boardgames" in ics.text


def _png(culoare=(200, 30, 30), w=40, h=10) -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), culoare).save(buf, format="PNG")
    return buf.getvalue()


def test_banner_eveniment(client, date_baza):
    """Bannerul: se încarcă, se leagă de eveniment, se servește public și dispare când nu-l mai folosește nimeni."""
    from datetime import datetime, timedelta

    from app.admin.calendar import sterge_bannere_nefolosite
    from app.db.models import BannerEveniment

    r = client.post("/api/admin/calendar/banner", files={"fisier": ("b.png", _png(), "image/png")})
    assert r.status_code == 201, r.text
    b = r.json()
    assert (b["latime"], b["inaltime"]) == (40, 10)
    # aceeași imagine = același banner
    assert client.post("/api/admin/calendar/banner", files={"fisier": ("x.png", _png(), "image/png")}).json()["id"] == b["id"]
    assert client.post("/api/admin/calendar/banner", files={"fisier": ("x.txt", b"nu e imagine", "text/plain")}).status_code == 422

    e = client.post("/api/admin/calendar", json=_eveniment(titlu="SmartHack", id_banner=b["id"])).json()
    assert e["banner"]["url"] == b["url"]
    img = client.get(b["url"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/admin/calendar/sugestii", params={"q": "smart"}).json()[0]["banner"]["id"] == b["id"]
    assert client.post("/api/admin/calendar", json=_eveniment(id_banner=99999)).status_code == 404

    # nefolosit și vechi: curățenia îl șterge; folosit sau proaspăt: rămâne
    assert sterge_bannere_nefolosite(date_baza, acum=datetime.now() + timedelta(days=2)) == 0
    client.delete(f"/api/admin/calendar/{e['id']}")
    assert date_baza.get(BannerEveniment, b["id"]) is not None  # proaspăt
    assert sterge_bannere_nefolosite(date_baza, acum=datetime.now() + timedelta(days=2)) == 1
    date_baza.commit()
    assert client.get(b["url"]).status_code == 404


def test_structura_anului_apare_in_calendar(client, db):
    from app.db.models import StructuraAn

    db.add_all([
        StructuraAn(an_univ="2026-2027", fel="vacanta", semestru=1, nume="Vacanța de iarnă", data_inceput=date(2026, 12, 24), data_sfarsit=date(2027, 1, 10)),
        StructuraAn(an_univ="2026-2027", fel="liber", semestru=1, nume="Ziua Națională a României", data_inceput=date(2026, 12, 1), data_sfarsit=date(2026, 12, 1)),
        StructuraAn(an_univ="2026-2027", fel="didactica", semestru=1, nume="Activitate didactică", data_inceput=date(2026, 10, 1), data_sfarsit=date(2026, 12, 23)),
        StructuraAn(an_univ="2026-2027", fel="sesiune", semestru=2, nume="Sesiune de examene, sem. II", data_inceput=date(2027, 5, 24), data_sfarsit=date(2027, 6, 13), pentru="terminali"),
    ])
    db.commit()
    client.cookies.clear()  # publice: le vede și un vizitator
    dec = {e["titlu"]: e for e in client.get("/api/calendar?luna=2026-12").json()["evenimente"] if e.get("structura")}
    assert set(dec) == {"Vacanța de iarnă", "Ziua Națională a României"}  # fără activitatea didactică
    v = dec["Vacanța de iarnă"]
    assert v["toata_ziua"] and v["categorie"] == "academic" and v["public"] and v["sfarsit"] == "2027-01-10T23:59"
    iun = [e["titlu"] for e in client.get("/api/calendar?luna=2027-06").json()["evenimente"] if e.get("structura")]
    assert iun == ["Sesiune de examene, sem. II (anii terminali)"]
    ics = client.post("/api/export/calendar-asmi/fisier", json={}).text
    assert "Vacanța de iarnă" in ics or "Vacan" in ics


def test_culoare_si_repetare_anuala(client, date_baza):
    r = client.post("/api/admin/calendar", json=_eveniment(
        titlu="Ziua ASMI", inceput="2026-11-20T18:00", sfarsit="2026-11-20T20:00", culoare="#FF8800", repeta_anual=True,
    ))
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["culoare"] == "#ff8800" and e["repeta_anual"] and "an_repetare" not in e
    # apare și în anii de după, cu datele mutate și linkul spre original; nu și înainte
    for an in (2027, 2030):
        x = [x for x in client.get(f"/api/calendar?luna={an}-11").json()["evenimente"] if x["id"] == e["id"]]
        assert len(x) == 1 and x[0]["inceput"] == f"{an}-11-20T18:00" and x[0]["an_repetare"] == an
        assert x[0]["inceput_original"] == "2026-11-20T18:00"
    assert not [x for x in client.get("/api/calendar?luna=2025-11").json()["evenimente"] if x["id"] == e["id"]]
    # o singură dată în luna originală
    assert [x.get("an_repetare") for x in client.get("/api/calendar?luna=2026-11").json()["evenimente"] if x["id"] == e["id"]] == [None]
    # culoare greșită; sală + anual
    assert client.post("/api/admin/calendar", json=_eveniment(culoare="rosu")).status_code == 422
    # fără culoare: înapoi la culoarea categoriei
    r = client.put(f"/api/admin/calendar/{e['id']}", json=_eveniment(titlu="Ziua ASMI", inceput="2026-11-20T18:00", sfarsit="2026-11-20T20:00"))
    assert r.json()["culoare"] is None and not r.json()["repeta_anual"]
    assert not [x for x in client.get("/api/calendar?luna=2027-11").json()["evenimente"] if x["id"] == e["id"]]


def test_anual_fara_sala_si_29_februarie(client, date_baza):
    s = _id_sala(date_baza, "S.101")
    r = client.post("/api/admin/calendar", json=_eveniment(inceput="2027-03-03T10:00", sfarsit="2027-03-03T12:00", id_sala=s, repeta_anual=True))
    assert r.status_code == 422 and "anual" in r.json()["detail"]
    e = client.post("/api/admin/calendar", json=_eveniment(
        titlu="Bisect", inceput="2028-02-29T00:00", sfarsit="2028-02-29T23:59", toata_ziua=True, repeta_anual=True,
    )).json()
    assert not [x for x in client.get("/api/calendar?luna=2029-02").json()["evenimente"] if x["id"] == e["id"]]
    assert [x["inceput"] for x in client.get("/api/calendar?luna=2032-02").json()["evenimente"] if x["id"] == e["id"]] == ["2032-02-29T00:00"]
