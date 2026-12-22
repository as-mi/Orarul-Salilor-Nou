"""Voluntarii: departamentele, trainingurile, departamentele presetate din import."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from app.auth import COOKIE_NAME
from app.db.models import Departament, DepartamentPresetat, User


def _departamente(db) -> dict[str, Departament]:
    deps = {
        c: Departament(cheie=c, nume=n, culoare=k, ordine=i)
        for i, (c, n, k) in enumerate(
            (("design-pr", "Design & PR", "#f472b6"), ("educational", "Educațional", "#4cc9f0"), ("human-resources", "Human Resources", "#6ee06a"))
        )
    }
    db.add_all(deps.values())
    db.commit()
    return deps


def _intra(client, fa_cookie, db, sub: str, email: str, *, verificat: bool = True) -> User:
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub=sub, email=email, realm=["student", "voluntar"], email_verificat=verificat))
    assert client.get("/api/eu/cont").status_code == 200
    db.expire_all()
    return db.scalar(select(User).where(User.sso_sub == sub))


def _preseteaza(db, email: str, dep: Departament) -> None:
    db.add(DepartamentPresetat(email=email, id_departament=dep.id, creat_de="test", creat_la=datetime.now()))
    db.commit()


def test_departamentul_presetat_se_pune_la_prima_conectare(client, fa_cookie, db):
    deps = _departamente(db)
    _preseteaza(db, "ana@asmi.ro", deps["educational"])
    u = _intra(client, fa_cookie, db, "ana", "Ana@asmi.ro")
    assert u.id_departament == deps["educational"].id
    assert db.get(DepartamentPresetat, "ana@asmi.ro") is None  # folosit o dată, apoi dispare


def test_fara_email_verificat_presetarea_asteapta(client, fa_cookie, db):
    deps = _departamente(db)
    _preseteaza(db, "ion@asmi.ro", deps["design-pr"])
    assert _intra(client, fa_cookie, db, "ion", "ion@asmi.ro", verificat=False).id_departament is None
    assert db.get(DepartamentPresetat, "ion@asmi.ro") is not None


def test_presetarea_nu_schimba_un_departament_ales(client, fa_cookie, db):
    deps = _departamente(db)
    u = _intra(client, fa_cookie, db, "ema", "ema@asmi.ro")
    u.id_departament = deps["human-resources"].id
    db.commit()
    _preseteaza(db, "ema@asmi.ro", deps["design-pr"])
    assert _intra(client, fa_cookie, db, "ema", "ema@asmi.ro").id_departament == deps["human-resources"].id


def test_stergerea_departamentului_lasa_voluntarul_fara(client, fa_cookie, db):
    deps = _departamente(db)
    u = _intra(client, fa_cookie, db, "dan", "dan@asmi.ro")
    u.id_departament = deps["design-pr"].id
    db.commit()
    db.delete(deps["design-pr"])
    db.commit()
    db.expire_all()
    assert db.get(User, u.id).id_departament is None


# ---------------------------------------------------------------- departamentele în „Customizează interfața”

DEP = "/api/admin/interfata/departamente"


def test_departamente_create_modificate_si_ordonate(client, db):
    _departamente(db)
    r = client.post(DEP, json={"nume": "  Relații   externe ", "culoare": "#AABBCC"})
    assert r.status_code == 201, r.text
    nou = r.json()
    assert (nou["cheie"], nou["nume"], nou["culoare"]) == ("relatii-externe", "Relații externe", "#aabbcc")

    # cheia nu se schimbă la redenumire; numele trebuie să rămână unic
    r = client.put(f"{DEP}/{nou['id']}", json={"nume": "Externe", "culoare": "#112233", "activ": False}).json()
    assert (r["cheie"], r["nume"], r["activ"]) == ("relatii-externe", "Externe", False)
    assert client.put(f"{DEP}/{nou['id']}", json={"nume": "design & pr", "culoare": "#112233"}).status_code == 409

    ids = [d["id"] for d in client.get(DEP).json()]
    ordonate = client.put(f"{DEP}/ordine", json={"ids": ids[::-1]}).json()
    assert [d["id"] for d in ordonate] == ids[::-1]
    assert client.put(f"{DEP}/ordine", json={"ids": ids[:2]}).status_code == 422

    publice = client.get("/api/interfata/departamente").json()
    assert [d["cheie"] for d in publice][0] == "relatii-externe"


def test_departament_invalid(client):
    assert client.post(DEP, json={"nume": "x", "culoare": "red"}).status_code == 422
    assert client.post(DEP, json={"nume": "   ", "culoare": "#112233"}).status_code == 422


def test_departamentele_cer_permisiunea_interfata(client, cookie_student):
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.get(DEP).status_code == 403
    assert client.get("/api/interfata/departamente").status_code == 200


# ---------------------------------------------------------------- alegerea din „Orarul meu”


def test_voluntarul_isi_alege_departamentul(client, fa_cookie, db):
    deps = _departamente(db)
    _intra(client, fa_cookie, db, "ana", "ana@asmi.ro")
    me = client.get("/api/me").json()
    assert (me["alege_departament"], me["departament"], me["traininguri"]) == (True, None, [])
    assert client.put("/api/eu/departament", json={"id_departament": deps["educational"].id}).status_code == 200
    assert client.get("/api/me").json()["departament"] == deps["educational"].id
    assert client.put("/api/eu/departament", json={"id_departament": None}).json() == {"departament": None}


def test_departament_oprit_sau_inexistent(client, fa_cookie, db):
    deps = _departamente(db)
    deps["design-pr"].activ = False
    db.commit()
    _intra(client, fa_cookie, db, "ana", "ana@asmi.ro")
    assert client.put("/api/eu/departament", json={"id_departament": deps["design-pr"].id}).status_code == 422
    assert client.put("/api/eu/departament", json={"id_departament": 9999}).status_code == 422


def test_doar_voluntarii_fara_cddd_isi_aleg_departamentul(client, fa_cookie, db):
    deps = _departamente(db)
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="stud", email="s@x.ro", realm=["student"]))
    assert client.get("/api/me").json()["alege_departament"] is False
    assert client.put("/api/eu/departament", json={"id_departament": deps["educational"].id}).status_code == 403
    client.cookies.set(COOKIE_NAME, fa_cookie(True, sub="cddd", email="c@asmi.ro", realm=["student", "voluntar", "cddd"]))
    assert client.get("/api/me").json()["alege_departament"] is False
    assert client.put("/api/eu/departament", json={"id_departament": deps["educational"].id}).status_code == 403


# ---------------------------------------------------------------- evenimentele pe departamente


def _eveniment_dep(client, titlu: str, *chei: str) -> None:
    from .test_export_calendar_asmi import ZI

    publicuri = [{"tip": "dep", "valoare": c} for c in chei]
    r = client.post("/api/admin/calendar", json={"titlu": titlu, "inceput": f"{ZI}T18:00", "sfarsit": f"{ZI}T20:00", "public": False, "publicuri": publicuri})
    assert r.status_code == 200, r.text


def _titluri_luna(client) -> set[str]:
    from .test_export_calendar_asmi import ZI

    return {e["titlu"] for e in client.get(f"/api/calendar?luna={ZI[:7]}").json()["evenimente"]}


def test_evenimentul_unui_departament_il_vad_membrii_si_cei_cu_training(client, fa_cookie, db):
    from app.db.models import VoluntarTraining

    deps = _departamente(db)
    _eveniment_dep(client, "Ședință Design", "design-pr")
    _eveniment_dep(client, "Bootcamp Edu și HR", "educational", "human-resources")

    membru = _intra(client, fa_cookie, db, "ana", "ana@asmi.ro")
    membru.id_departament = deps["design-pr"].id
    db.commit()
    instruit = _intra(client, fa_cookie, db, "ion", "ion@asmi.ro")
    db.add(VoluntarTraining(id_user=instruit.id, id_departament=deps["design-pr"].id))
    db.commit()
    _intra(client, fa_cookie, db, "dan", "dan@asmi.ro")  # voluntar fără departament

    _intra(client, fa_cookie, db, "ana", "ana@asmi.ro")
    assert _titluri_luna(client) >= {"Ședință Design"} and "Bootcamp Edu și HR" not in _titluri_luna(client)
    _intra(client, fa_cookie, db, "ion", "ion@asmi.ro")
    assert "Ședință Design" in _titluri_luna(client)
    _intra(client, fa_cookie, db, "dan", "dan@asmi.ro")
    assert not _titluri_luna(client) & {"Ședință Design", "Bootcamp Edu și HR"}

    # exportul „Calendar voluntari ASMI” (fișier și abonament) ține cont de departament
    from .test_export_calendar_asmi import _titluri

    _intra(client, fa_cookie, db, "ion", "ion@asmi.ro")
    ics = client.post("/api/export/calendar-asmi/fisier", json={"varianta": "voluntari"}).text
    assert "Ședință Design" in _titluri(ics) and "Bootcamp Edu și HR" not in _titluri(ics)
    url = client.post("/api/export/calendar-asmi/abonament", json={"varianta": "voluntari"}).json()["url"]
    client.cookies.clear()
    cale = url.split("/api/", 1)[1]
    assert "Ședință Design" in _titluri(client.get(f"/api/{cale}").text)
    # trainingul retras: la următoarea reîncărcare a feed-ului evenimentul dispare
    db.query(VoluntarTraining).delete()
    db.commit()
    assert "Ședință Design" not in _titluri(client.get(f"/api/{cale}").text)


def test_departament_necunoscut_in_public(client, db):
    _departamente(db)
    from .test_export_calendar_asmi import ZI

    r = client.post("/api/admin/calendar", json={"titlu": "X", "inceput": f"{ZI}T18:00", "sfarsit": f"{ZI}T20:00", "public": False, "publicuri": [{"tip": "dep", "valoare": "inexistent"}]})
    assert r.status_code == 422 and "inexistent" in r.text


def test_categoriile_pentru_voluntari(client):
    from .test_export_calendar_asmi import ZI

    for c in ("sedinta", "iesire", "bootcamp"):
        r = client.post("/api/admin/calendar", json={"titlu": c, "inceput": f"{ZI}T18:00", "sfarsit": f"{ZI}T20:00", "categorie": c})
        assert r.status_code == 200 and r.json()["categorie"] == c, r.text


# ---------------------------------------------------------------- panoul „Voluntari”


def _admin(client, fa_cookie) -> None:
    client.cookies.set(COOKIE_NAME, fa_cookie(True, sub="sef", email="sef@asmi.ro", realm=["cddd"]))


def _populeaza(client, fa_cookie, db) -> dict[str, Departament]:
    deps = _departamente(db)
    for i, (sub, dep) in enumerate((("ana", "design-pr"), ("bogdan", "design-pr"), ("cami", "educational"), ("dan", None))):
        u = _intra(client, fa_cookie, db, sub, f"{sub}@asmi.ro")
        u.nume = f"{sub.title()} Pop {i}"
        u.id_departament = deps[dep].id if dep else None
        db.commit()
    # un student oarecare nu apare
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="stud", email="stud@s.unibuc.ro", realm=["student"]))
    client.get("/api/eu/cont")
    _admin(client, fa_cookie)
    return deps


def test_lista_voluntarilor_cu_cautare_si_filtre(client, fa_cookie, db):
    deps = _populeaza(client, fa_cookie, db)
    r = client.get("/api/admin/voluntari").json()
    assert [v["email"] for v in r["voluntari"]] == ["ana@asmi.ro", "bogdan@asmi.ro", "cami@asmi.ro", "dan@asmi.ro"]
    assert r["total"] == r["toti"] == 4
    assert r["pe_departament"] == {str(deps["design-pr"].id): 2, str(deps["educational"].id): 1, "fara": 1}

    r = client.get(f"/api/admin/voluntari?departament={deps['design-pr'].id}").json()
    assert [v["email"] for v in r["voluntari"]] == ["ana@asmi.ro", "bogdan@asmi.ro"]
    assert r["toti"] == 4  # numărătorile nu țin cont de filtrul pe departament
    assert [v["email"] for v in client.get("/api/admin/voluntari?departament=fara").json()["voluntari"]] == ["dan@asmi.ro"]
    assert [v["email"] for v in client.get("/api/admin/voluntari?q=CAMI").json()["voluntari"]] == ["cami@asmi.ro"]
    assert client.get("/api/admin/voluntari?q=stud").json()["total"] == 0
    assert client.get("/api/admin/voluntari?departament=x").status_code == 422


def test_paginare(client, fa_cookie, db, monkeypatch):
    import sys

    panou = sys.modules["app.admin.voluntari"]

    _populeaza(client, fa_cookie, db)
    monkeypatch.setattr(panou, "PE_PAGINA", 3)
    r = client.get("/api/admin/voluntari?pagina=2").json()
    assert (r["pagina"], r["pagini"], len(r["voluntari"])) == (2, 2, 1)
    assert client.get("/api/admin/voluntari?pagina=9").json()["pagina"] == 2


def test_departament_si_traininguri(client, fa_cookie, db):
    deps = _populeaza(client, fa_cookie, db)
    dan = db.scalar(select(User).where(User.sso_sub == "dan"))
    url = f"/api/admin/voluntari/{dan.id}"

    r = client.put(f"{url}/traininguri", json={"ids": [deps["design-pr"].id, deps["educational"].id]})
    assert r.status_code == 200 and r.json()["traininguri"] == sorted([deps["design-pr"].id, deps["educational"].id])
    assert client.get(f"/api/admin/voluntari?training={deps['educational'].id}").json()["total"] == 1

    # devine membru Educațional: trainingul acolo nu mai are rost
    r = client.put(f"{url}/departament", json={"id_departament": deps["educational"].id}).json()
    assert r["departament"] == deps["educational"].id and r["traininguri"] == [deps["design-pr"].id]
    # trainingul la propriul departament se ignoră
    assert client.put(f"{url}/traininguri", json={"ids": [deps["educational"].id]}).json()["traininguri"] == []
    assert client.put(f"{url}/traininguri", json={"ids": [999]}).status_code == 422
    assert client.put(f"{url}/departament", json={"id_departament": 999}).status_code == 422
    assert client.put(f"{url}/departament", json={"id_departament": None}).json()["departament"] is None


def test_rolurile_cu_garzile_din_utilizatori(client, fa_cookie, db):
    _populeaza(client, fa_cookie, db)
    ana = db.scalar(select(User).where(User.sso_sub == "ana"))
    r = client.put(f"/api/admin/voluntari/{ana.id}/permisiuni", json={"chei": ["tutoriate"]})
    assert r.status_code == 200 and r.json()["acordate"] == ["tutoriate"]

    # un responsabil cu „voluntari” din panou: vede panoul, dar dă doar ce are, niciodată „utilizatori”
    from app.db.models import PermisiuneModel

    bogdan = db.scalar(select(User).where(User.sso_sub == "bogdan"))
    db.add(PermisiuneModel(id_user=bogdan.id, cheie="voluntari", acordat_de="test", acordat_la=datetime.now()))
    db.commit()
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="bogdan", email="bogdan@asmi.ro", realm=["student", "voluntar"]))
    r = client.get("/api/admin/voluntari")
    assert r.status_code == 200 and r.json()["poate_da"] == ["voluntari"]
    assert client.put(f"/api/admin/voluntari/{ana.id}/permisiuni", json={"chei": ["tutoriate", "evenimente"]}).status_code == 403
    assert client.put(f"/api/admin/voluntari/{ana.id}/permisiuni", json={"chei": ["tutoriate", "utilizatori"]}).status_code == 403
    assert client.put(f"/api/admin/voluntari/{bogdan.id}/permisiuni", json={"chei": []}).status_code == 403  # contul propriu

    # fără permisiune, panoul e închis
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="cami", email="cami@asmi.ro", realm=["student", "voluntar"]))
    assert client.get("/api/admin/voluntari").status_code == 403


# ---------------------------------------------------------------- importul din CSV


def _csv(client, text: str, **form):
    return client.post("/api/admin/voluntari/import", files={"fisier": ("v.csv", text.encode("utf-8"), "text/csv")}, data=form)


def test_modelul_de_import(client):
    r = client.get("/api/admin/voluntari/import/model")
    assert r.status_code == 200 and r.content.startswith(b"\xef\xbb\xbf")
    assert r.content.decode("utf-8-sig").splitlines()[0] == "email_asmi,departament"


def test_previzualizare_si_aplicare(client, fa_cookie, db):
    deps = _populeaza(client, fa_cookie, db)  # ana, bogdan: Design; cami: Educațional; dan: fără
    text = (
        "email_asmi;departament\n"
        "ANA@asmi.ro;Design & PR\n"          # la fel
        "cami@asmi.ro;hr\n"                   # schimbă Educațional → HR (după inițiale)
        "dan@asmi.ro;educational\n"           # nou
        "nou@asmi.ro;Design-PR\n"             # fără cont: presetare
        "rau;Design & PR\n"                   # email greșit
        "ion@asmi.ro;Marketing\n"             # departament necunoscut
        "dan@asmi.ro;Design & PR\n"           # dublură
    )
    r = _csv(client, text)
    assert r.status_code == 200, r.text
    j = r.json()
    assert [(x["email"], x["actiune"]) for x in j["randuri"]] == [
        ("ana@asmi.ro", "la_fel"), ("cami@asmi.ro", "schimba"), ("dan@asmi.ro", "nou"), ("nou@asmi.ro", "presetat"),
    ]
    cami = j["randuri"][1]
    assert (cami["de"], cami["departament"]) == (deps["educational"].id, deps["human-resources"].id)
    assert [e["rand"] for e in j["erori"]] == [6, 7, 8]
    assert j["aplicate"] == 0
    assert db.scalar(select(User).where(User.sso_sub == "dan")).id_departament is None  # doar previzualizare

    # se aplică doar rândurile bifate (3 = cami, 5 = nou); ana e „la fel”, dan rămâne neatins
    j = _csv(client, text, aplica="true", alese="2,3,5").json()
    assert j["aplicate"] == 2
    db.expire_all()
    assert db.scalar(select(User).where(User.sso_sub == "cami")).id_departament == deps["human-resources"].id
    assert db.scalar(select(User).where(User.sso_sub == "dan")).id_departament is None
    assert db.get(DepartamentPresetat, "nou@asmi.ro").id_departament == deps["design-pr"].id

    # la prima conectare, „nou” primește departamentul
    assert _intra(client, fa_cookie, db, "nou", "nou@asmi.ro").id_departament == deps["design-pr"].id


def test_import_fara_cap_de_tabel_si_fisiere_rele(client, fa_cookie, db):
    _populeaza(client, fa_cookie, db)
    assert [x["actiune"] for x in _csv(client, "dan@asmi.ro,Educațional\n").json()["randuri"]] == ["nou"]
    assert _csv(client, "nume,prenume\nx,y\n").status_code == 422
    r = client.post("/api/admin/voluntari/import", files={"fisier": ("v.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 422


def test_overview_voluntari(client, fa_cookie, db):
    deps = _populeaza(client, fa_cookie, db)
    _preseteaza(db, "viitor@asmi.ro", deps["educational"])
    v = client.get("/api/admin/overview").json()["voluntari"]
    assert (v["total"], v["fara"], v["presetate"]) == (4, 1, 1)
    assert [(d["nume"], d["n"]) for d in v["departamente"]] == [("Design & PR", 2), ("Educațional", 1), ("Human Resources", 0)]
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="cami", email="cami@asmi.ro", realm=["student", "voluntar"], client=["evenimente"]))
    assert client.get("/api/admin/overview").json()["voluntari"] is None
