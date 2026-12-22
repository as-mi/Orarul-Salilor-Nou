"""Permisiunile pe secțiuni ale panoului, gestiunea conturilor și cererea rolului de profesor."""
from __future__ import annotations

import json

import pytest

from app.auth import COOKIE_NAME
from app.conturi import asigura_cont
from app.db.models import Profesor, User
from app.db.vocabular import CHEI_PERMISIUNE
from app.permisiuni import din_sso


def _ca(client, cookie: str | None) -> None:
    client.cookies.clear()
    if cookie:
        client.cookies.set(COOKIE_NAME, cookie)


def _id_cont(client, cookie: str) -> int:
    """Contul se creează la prima cerere autentificată; întoarce id-ul lui."""
    _ca(client, cookie)
    return client.get("/api/eu/cont").json()["id"]


@pytest.fixture
def ana(fa_cookie):
    return fa_cookie(False, sub="ana", nume="Ana Pop", email="ana@asmi.ro")


@pytest.fixture
def admin(fa_cookie):
    return fa_cookie(True, sub="adm", nume="Admin CDDD", email="adm@asmi.ro", realm=["cddd"])


@pytest.fixture
def popescu(db) -> Profesor:
    p = Profesor(nume="Popescu Ion", slug="popescu-ion")
    db.add(p)
    db.commit()
    return p


# ------------------------------------------------------------ rolurile SSO


def test_din_sso_rol_de_client_si_oficiu():
    assert din_sso(["decanat"], ["responsabil-tutoriate", "necunoscut"]) == {
        "statistici", "structura", "evenimente", "sesizari", "tutoriate",
    }
    assert din_sso([], ["orar-profesori"]) == {"orar_profesori"}
    assert din_sso(["student"], []) == frozenset()


def test_cheie_necunoscuta_e_refuzata_la_definire():
    from app.admin.deps import cere_permisiune

    with pytest.raises(ValueError):
        cere_permisiune("nu-exista")


def test_contul_tine_rolurile_sso_de_la_ultima_intrare(db):
    sesiune = {"sub": "x", "nume": "X", "email": "x@asmi.ro", "roluri_realm": ["secretar"], "roluri_client": ["review"]}
    u = asigura_cont(db, sesiune)
    assert json.loads(u.roluri_sso) == {"realm": ["secretar"], "client": ["review"]}
    u2 = asigura_cont(db, {**sesiune, "roluri_realm": []})
    assert u2.id == u.id and json.loads(u2.roluri_sso)["realm"] == []


# ------------------------------------------------------------ accesul pe secțiuni


def test_fara_cont_401_fara_permisiune_403(client, cookie_student):
    _ca(client, None)
    assert client.get("/api/admin/overview").status_code == 401
    _ca(client, cookie_student)
    for url in ("/api/admin/overview", "/api/admin/utilizatori", "/api/admin/structura/ani"):
        assert client.get(url).status_code == 403, url


def test_rolul_de_client_deschide_doar_sectiunea_lui(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="s", client=["structura"]))
    assert client.get("/api/admin/overview").status_code == 200
    assert client.get("/api/admin/structura/ani").status_code == 200
    for url in (
        "/api/admin/incarcare/istoric",
        "/api/admin/calendar/optiuni",
        "/api/admin/utilizatori",
        "/api/admin/schema",
        "/api/admin/generator/vocabular",
        "/api/admin/generator/campanii/surse",
    ):
        assert client.get(url).status_code == 403, url


def test_overview_arata_doar_sectiunile_permise(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="s", client=["structura"]))
    o = client.get("/api/admin/overview").json()
    assert o["structura"] is not None and o["structura"]["termene"]
    assert [k for k, v in o.items() if v is not None] == ["structura"]


def test_overview_adminului_are_toate_sectiunile_in_ordinea_meniului(client, fa_cookie):
    _ca(client, fa_cookie(True, sub="a"))
    o = client.get("/api/admin/overview").json()
    assert list(o) == ["citire", "sesizari", "sali", "structura", "calendar", "voluntari", "utilizatori", "interfata", "incarcare"]
    assert all(v is not None for v in o.values())


def test_overview_rezervari_si_evenimente_care_urmeaza(client, db, fa_cookie):
    from datetime import date, timedelta

    from app.db.models import Sala

    db.add(Sala(nume="S.101", slug="s-101", tip="fizica"))
    db.commit()

    _ca(client, fa_cookie(True, sub="a"))
    sala = [x for x in client.get("/api/admin/sali-admin").json()["sali"] if not x["blocata"]]
    maine = (date.today() + timedelta(days=1)).isoformat()
    r = client.post("/api/admin/sali-admin/rezervari", json={
        "id_sala": sala[0]["id"], "data": maine, "ora_inceput": "10:00", "ora_sfarsit": "12:00", "motiv": "Ședință CDDD",
    })
    assert r.status_code in (200, 201), r.text
    e = client.post("/api/admin/calendar", json={
        "titlu": "Seara de boardgames", "categorie": "activitate", "toata_ziua": False,
        "inceput": f"{maine}T18:00", "sfarsit": f"{maine}T18:00", "fara_sfarsit": True, "public": True, "publicuri": [],
    })
    assert e.status_code in (200, 201), e.text
    o = client.get("/api/admin/overview").json()
    assert {"data": maine, "de": "10:00", "pana": "12:00", "sala": sala[0]["nume"], "motiv": "Ședință CDDD"} in o["sali"]["urmatoare"]
    ev = next(x for x in o["calendar"]["urmatoare"] if x["titlu"] == "Seara de boardgames")
    assert ev["fara_sfarsit"] is True


def test_oficiul_secretar_aduce_setul_lui(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="sec", realm=["secretar"]))
    assert client.get("/api/admin/incarcare/istoric").status_code == 200
    assert client.get("/api/admin/calendar/optiuni").status_code == 200
    assert client.get("/api/admin/sali-admin").status_code == 200
    assert client.get("/api/admin/structura/ani").status_code == 403


def test_blocarea_salilor_ramane_la_admin(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="ev", client=["evenimente"]))
    assert client.put("/api/admin/sali-admin/1/blocata", json={"blocata": True}).status_code == 403


def test_review_vede_coada_dar_nu_porneste_citirea(client, fa_cookie):
    _ca(client, fa_cookie(False, sub="rev", client=["review"]))
    assert client.get("/api/admin/citire-web").status_code == 200
    assert client.post("/api/admin/citire-web", json={}).status_code == 403


def test_me_spune_permisiunile(client, fa_cookie, cookie_student, admin):
    _ca(client, fa_cookie(False, sub="s", client=["structura"]))
    me = client.get("/api/me").json()
    assert me["permisiuni"] == ["structura"] and me["are_panou"] and me["rol"] == "student"
    _ca(client, cookie_student)
    me = client.get("/api/me").json()
    assert me["permisiuni"] == [] and not me["are_panou"]
    _ca(client, admin)
    assert sorted(client.get("/api/me").json()["permisiuni"]) == sorted(CHEI_PERMISIUNE)


# ------------------------------------------------------------ permisiunile acordate din panou


def test_permisiunea_acordata_din_panou_se_adauga_peste_sso(client, ana, admin):
    id_ana = _id_cont(client, ana)
    assert client.get("/api/admin/structura/ani").status_code == 403

    _ca(client, admin)
    r = client.put(f"/api/admin/utilizatori/{id_ana}/permisiuni", json={"chei": ["structura"]})
    assert r.status_code == 200, r.text
    rand = next(u for u in client.get("/api/admin/utilizatori").json()["utilizatori"] if u["id"] == id_ana)
    assert rand["acordate"] == ["structura"] and rand["din_sso"] == []

    _ca(client, ana)
    assert client.get("/api/admin/structura/ani").status_code == 200
    assert client.get("/api/me").json()["permisiuni"] == ["structura"]

    _ca(client, admin)
    client.put(f"/api/admin/utilizatori/{id_ana}/permisiuni", json={"chei": []})
    _ca(client, ana)
    assert client.get("/api/admin/structura/ani").status_code == 403


def test_lista_arata_ce_vine_din_sso(client, fa_cookie, admin):
    id_sec = _id_cont(client, fa_cookie(False, sub="sec", nume="Secretara", email="s@asmi.ro", realm=["secretar"]))
    _id_cont(client, admin)  # la intrare (/auth/callback) contul se creează; aici, prin /api/eu
    rasp = client.get("/api/admin/utilizatori").json()
    rand = next(u for u in rasp["utilizatori"] if u["id"] == id_sec)
    assert set(rand["din_sso"]) == {"editare", "sesizari", "incarcare", "evenimente"}
    assert {c["cheie"] for c in rasp["chei"]} == set(CHEI_PERMISIUNE)
    assert rasp["eu"] == next(u["id"] for u in rasp["utilizatori"] if u["nume"] == "Admin CDDD")


def test_cheile_invalide_sunt_refuzate(client, ana, admin):
    id_ana = _id_cont(client, ana)
    _ca(client, admin)
    r = client.put(f"/api/admin/utilizatori/{id_ana}/permisiuni", json={"chei": ["root"]})
    assert r.status_code == 422


# ------------------------------------------------------------ gărzile împotriva escaladării


def test_cine_are_utilizatori_nu_poate_da_utilizatori(client, fa_cookie, ana, admin):
    id_ana = _id_cont(client, ana)
    gigel = fa_cookie(False, sub="gigel", client=["utilizatori", "structura"])
    _ca(client, gigel)
    url = f"/api/admin/utilizatori/{id_ana}/permisiuni"
    assert client.put(url, json={"chei": ["utilizatori"]}).status_code == 403
    assert client.put(url, json={"chei": ["structura"]}).status_code == 200
    _ca(client, admin)
    assert client.put(url, json={"chei": ["structura", "utilizatori"]}).status_code == 200
    # și retragerea ei e doar pentru admin
    _ca(client, gigel)
    assert client.put(url, json={"chei": ["structura"]}).status_code == 403


def test_nimeni_nu_isi_schimba_propriile_permisiuni(client, admin, fa_cookie):
    eu = _id_cont(client, fa_cookie(False, sub="gigel", client=["utilizatori"]))
    assert client.put(f"/api/admin/utilizatori/{eu}/permisiuni", json={"chei": ["structura"]}).status_code == 403
    eu_admin = _id_cont(client, admin)
    assert client.put(f"/api/admin/utilizatori/{eu_admin}/permisiuni", json={"chei": []}).status_code == 403


def test_rolul_admin_nu_se_da_din_panou(client, ana, admin):
    id_ana = _id_cont(client, ana)
    _ca(client, admin)
    assert client.put(f"/api/admin/utilizatori/{id_ana}/rol", json={"rol": "admin"}).status_code == 422
    r = client.put(f"/api/admin/utilizatori/{id_ana}/rol", json={"rol": "voluntar"})
    assert r.status_code == 200 and r.json()["rol"] == "voluntar"


def test_cont_inexistent_404(client):
    assert client.put("/api/admin/utilizatori/999/rol", json={"rol": "student"}).status_code == 404


# ------------------------------------------------------------ rolul de profesor


def test_cererea_de_profesor_aprobata_leaga_profesorul(client, db, ana, admin, popescu):
    _ca(client, ana)
    gasiti = client.get("/api/eu/profesori", params={"q": "pope"}).json()["profesori"]
    assert gasiti == [{"id": popescu.id_profesor, "nume": "Popescu Ion"}]
    r = client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor})
    assert r.status_code == 200 and r.json()["cerere"]["nume"] == "Popescu Ion"
    id_ana = r.json()["id"]

    _ca(client, admin)
    rand = next(u for u in client.get("/api/admin/utilizatori").json()["utilizatori"] if u["id"] == id_ana)
    assert rand["cerere"] == {"id": popescu.id_profesor, "nume": "Popescu Ion"}
    r = client.post(f"/api/admin/utilizatori/{id_ana}/cerere", json={"actiune": "aproba"})
    assert r.status_code == 200 and r.json()["rol"] == "profesor" and r.json()["cerere"] is None

    db.expire_all()
    assert db.get(Profesor, popescu.id_profesor).id_user == id_ana
    _ca(client, ana)
    cont = client.get("/api/eu/cont").json()
    assert cont["rol"] == "profesor" and cont["profesor"]["nume"] == "Popescu Ion"
    assert client.get("/api/me").json()["rol"] == "profesor"


def test_cererea_respinsa_si_retrasa(client, ana, admin, popescu):
    _ca(client, ana)
    id_ana = client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor}).json()["id"]
    assert client.delete("/api/eu/cerere-profesor").json()["cerere"] is None
    client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor})

    _ca(client, admin)
    r = client.post(f"/api/admin/utilizatori/{id_ana}/cerere", json={"actiune": "respinge"}).json()
    assert r["rol"] == "student" and r["cerere"] is None
    assert client.post(f"/api/admin/utilizatori/{id_ana}/cerere", json={"actiune": "aproba"}).status_code == 409


def test_cererea_pentru_profesor_inexistent(client, ana):
    _ca(client, ana)
    assert client.put("/api/eu/cerere-profesor", json={"id_profesor": 404}).status_code == 404


def test_rolul_de_profesor_cere_profesorul_si_se_desface(client, db, ana, admin, popescu):
    id_ana = _id_cont(client, ana)
    _ca(client, admin)
    url = f"/api/admin/utilizatori/{id_ana}/rol"
    assert client.put(url, json={"rol": "profesor"}).status_code == 422
    r = client.put(url, json={"rol": "profesor", "id_profesor": popescu.id_profesor})
    assert r.status_code == 200 and r.json()["profesor"]["id"] == popescu.id_profesor

    client.put(url, json={"rol": "student"})
    db.expire_all()
    assert db.get(Profesor, popescu.id_profesor).id_user is None


def test_profesorul_legat_de_alt_cont_nu_se_mai_da(client, ana, admin, fa_cookie, popescu):
    id_ana = _id_cont(client, ana)
    ion = fa_cookie(False, sub="ion", nume="Ion", email="ion@asmi.ro")
    id_ion = _id_cont(client, ion)
    _ca(client, admin)
    client.put(f"/api/admin/utilizatori/{id_ana}/rol", json={"rol": "profesor", "id_profesor": popescu.id_profesor})
    r = client.put(f"/api/admin/utilizatori/{id_ion}/rol", json={"rol": "profesor", "id_profesor": popescu.id_profesor})
    assert r.status_code == 409

    _ca(client, ion)
    assert client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor}).status_code == 409


# ------------------------------------------------------------ după review


def test_legarea_dupa_email_cere_email_verificat(db):
    vechi = User(nume="Prof Vechi", email="prof@asmi.ro", rol="voluntar")
    db.add(vechi)
    db.commit()
    sesiune = {"sub": "intrus", "nume": "Intrus", "email": "prof@asmi.ro", "email_verificat": False}
    u = asigura_cont(db, sesiune)
    assert u.id != vechi.id and u.email is None and u.rol == "student"
    u2 = asigura_cont(db, {**sesiune, "sub": "proprietar", "email_verificat": True})
    assert u2.id == vechi.id and u2.sso_sub == "proprietar" and u2.rol == "voluntar"


def test_cine_nu_e_admin_nu_atinge_conturile_protejate(client, fa_cookie, ana, admin):
    gigel = fa_cookie(False, sub="gigel", client=["utilizatori", "structura"])
    id_admin = _id_cont(client, admin)
    id_coleg = _id_cont(client, fa_cookie(False, sub="coleg", nume="Coleg", email="c@asmi.ro", client=["utilizatori"]))
    _ca(client, gigel)
    for uid in (id_admin, id_coleg):
        assert client.put(f"/api/admin/utilizatori/{uid}/rol", json={"rol": "voluntar"}).status_code == 403
        assert client.put(f"/api/admin/utilizatori/{uid}/permisiuni", json={"chei": ["structura"]}).status_code == 403


def test_dai_doar_ce_ai(client, fa_cookie, ana):
    id_ana = _id_cont(client, ana)
    _ca(client, fa_cookie(False, sub="gigel", client=["utilizatori", "structura"]))
    url = f"/api/admin/utilizatori/{id_ana}/permisiuni"
    assert client.put(url, json={"chei": ["incarcare"]}).status_code == 403
    assert client.put(url, json={"chei": ["structura"]}).status_code == 200


def test_nimeni_nu_isi_schimba_rolul_sau_cererea(client, admin, popescu):
    eu = _id_cont(client, admin)
    client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor})
    assert client.put(f"/api/admin/utilizatori/{eu}/rol", json={"rol": "voluntar"}).status_code == 403
    assert client.post(f"/api/admin/utilizatori/{eu}/cerere", json={"actiune": "aproba"}).status_code == 403


def test_cererile_nu_depind_de_cautare(client, ana, admin, popescu):
    _ca(client, ana)
    client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor})
    _ca(client, admin)
    rasp = client.get("/api/admin/utilizatori", params={"q": "nimeni-nu-se-numeste-asa"}).json()
    assert rasp["utilizatori"] == [] and [c["nume"] for c in rasp["cereri"]] == ["Ana Pop"]


def test_cautarea_trateaza_procentul_ca_text(client, ana, admin):
    _id_cont(client, ana)
    _ca(client, admin)
    assert client.get("/api/admin/utilizatori", params={"q": "%"}).json()["utilizatori"] == []


def test_lista_face_un_numar_fix_de_interogari(client, db_engine, fa_cookie, admin):
    from sqlalchemy import event

    for i in range(15):
        _id_cont(client, fa_cookie(False, sub=f"u{i}", nume=f"U{i}", email=f"u{i}@asmi.ro"))
    _ca(client, admin)
    interogari: list[str] = []
    asculta = lambda *a: interogari.append(a[2])  # noqa: E731
    event.listen(db_engine, "before_cursor_execute", asculta)
    try:
        assert client.get("/api/admin/utilizatori").status_code == 200
    finally:
        event.remove(db_engine, "before_cursor_execute", asculta)
    assert len(interogari) < 15, len(interogari)


def test_profesor_vechi_fara_legatura_poate_cere(client, db, ana, popescu):
    id_ana = _id_cont(client, ana)
    u = db.get(User, id_ana)
    u.rol = "profesor"
    db.commit()
    assert client.put("/api/eu/cerere-profesor", json={"id_profesor": popescu.id_profesor}).status_code == 200


def test_prima_intrare_concurenta_nu_da_500(db, monkeypatch):
    """Două cereri simultane ale unui cont nou: ambele nu-l găsesc, a doua pică la inserare pe
    SSO_SUB unic și trebuie să ia contul creat de prima, nu să dea 500."""
    from app import conturi

    db.add(User(nume="D", email="d@asmi.ro", sso_sub="dublu"))  # „prima cerere”
    db.commit()
    real = conturi._dupa_sub
    ratari = iter([True])
    monkeypatch.setattr(conturi, "_dupa_sub", lambda s, sub: None if next(ratari, False) else real(s, sub))
    u = asigura_cont(db, {"sub": "dublu", "nume": "D", "email": "d@asmi.ro", "email_verificat": True})
    assert u.sso_sub == "dublu" and db.query(User).filter_by(sso_sub="dublu").count() == 1
