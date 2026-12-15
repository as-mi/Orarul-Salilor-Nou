from .test_import import CSV


def _incarca(client):
    r = client.post(
        "/api/admin/incarcare/aplica",
        data={"an": "2026-2027", "semestru": "1"},
        files={"fisier": ("o.csv", CSV.encode(), "text/csv")},
    )
    assert r.status_code == 200


def test_optiuni_si_orarul_grupei(client):
    _incarca(client)
    client.cookies.clear()  # rutele sunt publice
    o = client.get("/api/orar/optiuni").json()
    g141 = next(g for g in o["grupe"] if g["nume"] == "Grupa 141")
    assert g141 == {"slug": "grupa-141", "nume": "Grupa 141", "nivel": "licenta", "domeniu": "INFO",
                    "an": 1, "semigrupe": ["Gr_1"]}
    master = next(g for g in o["grupe"] if g["nume"].startswith("Master"))
    assert master["nivel"] == "master"

    r = client.get("/api/orar/grupa/grupa-141").json()
    materii = sorted(a["materie"] for a in r["activitati"])
    # cursul seriei, laboratorul semigrupei, seminarul grupei, opționalul legat de serie
    assert materii == ["BD", "Geom&AlgLin", "ProgFunc", "StructDate"]
    r142 = client.get("/api/orar/grupa/grupa-142").json()
    # laboratorul semigrupei Gr_1 a grupei 141 nu apare la 142 (frate)
    assert all(not (a["materie"] == "BD" and a["semigrupa"] == "Gr_1") for a in r142["activitati"])
    assert client.get("/api/orar/grupa/nu-exista").status_code == 404


def test_sala_profesor_ocupare_si_libere(client):
    _incarca(client)
    sala = client.get("/api/orar/sala/amf-501").json()
    assert [a["materie"] for a in sala["activitati"]] == ["Geom&AlgLin"]
    prof = client.get("/api/orar/profesor/stan-f").json()
    assert {a["frecventa"] for a in prof["activitati"]} == {"SI", "SP"}
    oc = client.get("/api/orar/sali").json()
    l410 = next(s for s in oc["sali"] if s["nume"] == "L.410")
    assert l410["ore"] == 2.0  # două laboratoare de 2h, fiecare din două în două săptămâni
    # 2026-10-12 e luni
    lib = client.get("/api/orar/sali-libere", params={"data": "2026-10-12", "de_la": "10:00", "pana_la": "11:00"}).json()
    nume = {s["nume"] for s in lib["libere"]}
    assert lib["zi"] == "Luni" and "Amf.501" not in nume and "L.410" in nume
    gresit = client.get("/api/orar/sali-libere", params={"data": "2026-10-12", "de_la": "11:00", "pana_la": "10:00"})
    assert gresit.status_code == 422
