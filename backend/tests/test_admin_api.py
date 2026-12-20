from app.auth import COOKIE_NAME

from .test_import import CSV


def _fisier(text: str = CSV):
    return {"fisier": ("orar.csv", text.encode(), "text/csv")}


def test_acces_doar_pentru_admin(client, cookie_student):
    client.cookies.clear()
    assert client.get("/api/admin/schema").status_code == 401
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.get("/api/admin/schema").status_code == 403


def test_previzualizare_aplicare_si_perioada_implicita(client):
    date = {"an": "2026-2027", "semestru": "1"}
    p = client.post("/api/admin/incarcare/previzualizare", data=date, files=_fisier()).json()
    assert p["valid"] and p["activitati"] == 7 and p["inlocuieste"]["ore_existente"] == 0
    assert "Stamate D" in p["noi"]["profesori"]
    assert any(f["cale"] == "INFO › Seria 14 › Grupa 141" for f in p["formatiuni"])

    r = client.post("/api/admin/incarcare/aplica", data=date, files=_fisier())
    assert r.status_code == 200 and r.json()["rezultat"]["ore_inserate"] == 7

    p2 = client.post("/api/admin/incarcare/previzualizare", data=date, files=_fisier()).json()
    assert p2["inlocuieste"]["ore_existente"] == 7 and p2["noi"]["profesori"] == []

    per = client.get("/api/admin/perioade").json()
    assert per["efectiva"] == per["perioade"][0]["id"]  # fără implicită: cea mai recentă cu ore
    client.post("/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "2"}, files=_fisier())
    ids = {(x["an"], x["semestru"]): x["id"] for x in client.get("/api/admin/perioade").json()["perioade"]}
    client.post(f"/api/admin/perioade/{ids[('2026-2027', 1)]}/implicita")
    rez = client.post(f"/api/admin/perioade/{ids[('2026-2027', 2)]}/implicita").json()
    assert [x["semestru"] for x in rez["perioade"] if x["implicita"]] == [2]
    assert client.get("/api/admin/overview").json()["incarcare"]["perioada"]["semestru"] == 2


def test_import_cu_erori_e_refuzat(client):
    r = client.post(
        "/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "1"},
        files=_fisier("formatiune,zi,ore,materie\nINFO Grupa 141,Lunes,10-12,BD\n"),
    )
    assert r.status_code == 422
    r = client.post(
        "/api/admin/incarcare/previzualizare", data={"an": "2026-2028", "semestru": "1"},
        files=_fisier(),
    )
    assert r.status_code == 422


def test_structura_anului(client):
    an = "2026-2027"
    baza = {"an_univ": an, "semestru": 1, "pentru": "toti"}
    r = client.post("/api/admin/structura/perioade", json={
        **baza, "fel": "didactica", "data_inceput": "2026-10-01", "data_sfarsit": "2026-10-18"})
    assert r.status_code == 200
    s = r.json()
    assert [w["numar"] for w in s["saptamani"]] == [1, 2, 3]
    assert s["saptamani"][1]["paritate"] == "SP"
    assert "activitatea didactică din semestrul 2" in s["lipsa"]

    gresit = client.post("/api/admin/structura/perioade", json={
        **baza, "fel": "vacanta", "data_inceput": "2027-10-01", "data_sfarsit": "2027-10-02"})
    assert gresit.status_code == 422 and "trebuie să cadă între" in gresit.json()["detail"]
    gresit = client.post("/api/admin/structura/perioade", json={
        **baza, "fel": "vacanta", "saptamana": 3, "data_inceput": "2026-10-20", "data_sfarsit": "2026-10-21"})
    assert gresit.status_code == 422

    id_ = s["perioade"][0]["id"]
    s = client.put(f"/api/admin/structura/perioade/{id_}", json={
        **baza, "fel": "didactica", "data_inceput": "2026-10-05", "data_sfarsit": "2026-10-11"}).json()
    assert [w["numar"] for w in s["saptamani"]] == [1]
    s = client.delete(f"/api/admin/structura/perioade/{id_}").json()
    assert s["perioade"] == []
    ani = client.get("/api/admin/structura/ani").json()
    assert any(t["an"] == an for t in ani["termene"])


def test_schema_si_randuri_mascate(client, db):
    from datetime import datetime

    from app.db.models import SsoSesiune, User

    u = User(nume="X", rol="student", orar_automat=True)
    db.add(u)
    db.flush()
    acum = datetime.now()
    db.add(SsoSesiune(id="secret-id", id_user=u.id, roluri="{}", creata_la=acum,
                      verificat_la=acum, expira_la=acum, refresh_token="tok"))
    db.commit()
    s = client.get("/api/admin/schema").json()
    nume = {t["nume"] for t in s["tabele"]}
    assert {"ORA", "ORA_GRUPA", "USER", "STRUCTURA_AN", "SETARE"} <= nume
    assert "VERSIUNE_ORAR" in nume and not {"ORA_ARHIVA", "ORAR_PROFESOR"} & nume
    ora = next(t for t in s["tabele"] if t["nume"] == "ORA")
    assert next(c for c in ora["coloane"] if c["nume"] == "ID_GRUPA")["fk"] == ["GRUPA.ID_GRUPA"]
    r = client.get("/api/admin/schema/SSO_SESIUNE/randuri").json()
    rand = dict(zip(r["coloane"], r["randuri"][0], strict=True))
    assert rand["ID"] == "••••" and rand["REFRESH_TOKEN"] == "••••" and rand["ID_TOKEN"] is None
    assert client.get("/api/admin/schema/NU_EXISTA/randuri").status_code == 404


def test_versiuni_orar_descarcare_diferente_restaurare(client):
    date = {"an": "2026-2027", "semestru": "1"}
    client.post("/api/admin/incarcare/aplica", data=date, files=_fisier())
    fara_joi = "\n".join(x for x in CSV.splitlines() if "StructDate" not in x) + "\n"
    assert client.post("/api/admin/incarcare/aplica", data=date, files=_fisier(fara_joi)).json()["rezultat"]["ore_inserate"] == 6

    pid = client.get("/api/admin/perioade").json()["perioade"][0]["id"]
    v = client.get(f"/api/admin/perioade/{pid}/versiuni").json()
    assert [(x["numar"], x["nr_ore"], x["in_vigoare"]) for x in v["versiuni"]] == [(2, 6, True), (1, 7, False)]
    assert v["ore_acum"] == 6
    v1 = v["versiuni"][1]["id"]

    assert client.get(f"/api/admin/versiuni/{v1}/fisier").text == CSV

    d = client.get(f"/api/admin/versiuni/{v1}/diferente").json()
    assert d["fata_de"] == 2 and d["total_minus"] == 0 and d["total_plus"] == 1
    assert d["in_plus"][0]["materie"] == "StructDate" and d["in_plus"][0]["zi"] == "Joi"

    r = client.post(f"/api/admin/versiuni/{v1}/restaureaza")
    assert r.status_code == 200 and r.json()["rezultat"]["ore_inserate"] == 7
    v = client.get(f"/api/admin/perioade/{pid}/versiuni").json()
    assert v["versiuni"][0]["numar"] == 3 and v["versiuni"][0]["restaurata_din"] == 1 and v["ore_acum"] == 7
    assert client.get("/api/admin/versiuni/999/fisier").status_code == 404


def test_structura_import_csv(client):
    an = "2026-2027"
    r = client.get(f"/api/admin/structura/sablon.csv?an={an}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    sablon = r.content
    assert sablon.decode().startswith("fel;semestru;nume;inceput;sfarsit;saptamana;pentru")
    assert client.get("/api/admin/structura/sablon.csv?an=2026").status_code == 422

    def importa(continut: bytes, inlocuieste: bool = False):
        return client.post(
            "/api/admin/structura/import",
            data={"an": an, "inlocuieste": str(inlocuieste).lower()},
            files={"fisier": ("s.csv", continut, "text/csv")},
        )

    # șablonul, importat neschimbat, e un an complet
    r = importa(sablon)
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["importate"] == 9 and s["configurat"]
    assert [w["numar"] for w in s["saptamani"]] == [*range(1, 15)] * 2

    # etichetele cu diacritice, datele ISO și virgula ca separator merg și ele;
    # fără „înlocuiește”, perioadele se adaugă
    r = importa("Fel,Semestru,Început,Sfârșit\nZi liberă,,2026-12-01,2026-12-01\n".encode())
    assert r.status_code == 200, r.text
    assert len(r.json()["perioade"]) == 10

    # un rând greșit: nu se salvează nimic, iar eroarea spune rândul
    r = importa(b"fel;semestru;inceput;sfarsit\nvacanta;;01.07.2027;02.07.2027\ndidactica;;01.10.2026;02.10.2026\n")
    assert r.status_code == 422
    assert "rândul 3" in r.json()["detail"] and "semestrul" in r.json()["detail"]
    assert len(client.get(f"/api/admin/structura?an={an}").json()["perioade"]) == 10

    r = importa(b"fel;inceput;sfarsit\nvacanta;01.07.2028;02.07.2028\n")
    assert r.status_code == 422 and "trebuie să cadă între" in r.json()["detail"]
    assert importa(b"nume;semestru\nx;1\n").status_code == 422

    # „înlocuiește”: fișierul devine structura întreagă a anului
    r = importa(b"fel;semestru;inceput;sfarsit\ndidactica;1;05.10.2026;11.10.2026\n", inlocuieste=True)
    assert r.status_code == 200
    assert len(r.json()["perioade"]) == 1
