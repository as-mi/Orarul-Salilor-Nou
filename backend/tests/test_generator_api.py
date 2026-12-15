"""API-ul generatorului, cap-coadă pe orarul de test: preluarea cerințelor, resursele,
disponibilitatea, o rulare executată de worker, editarea unei variante și publicarea ei."""
from __future__ import annotations

from sqlalchemy.orm import sessionmaker

from app.generator import worker

from .test_orar_public import _incarca


def _perioada(client) -> int:
    return next(p["id"] for p in client.get("/api/admin/generator/perioade").json() if p["ore"])


def test_flux_complet(client, db_engine, monkeypatch):
    _incarca(client)
    pid = _perioada(client)

    # rularea cere cerințe
    assert client.post(f"/api/admin/generator/{pid}/rulari", json={}).status_code == 409
    rez = client.post(f"/api/admin/generator/{pid}/preia").json()
    assert rez["activitati"] > 0
    variante = client.get(f"/api/admin/generator/{pid}/variante").json()
    assert [v["sursa"] for v in variante] == ["orar_actual"]

    cerinte = client.get(f"/api/admin/generator/{pid}/cerinte").json()
    assert len(cerinte) == rez["activitati"]
    c0 = cerinte[0]
    assert client.put(f"/api/admin/generator/cerinte/{c0['id']}", json={"tipar": "gresit"}).status_code == 422
    assert client.put(f"/api/admin/generator/cerinte/{c0['id']}", json={"nr_studenti": 30}).json() == {"ok": True}

    res = client.get(f"/api/admin/generator/{pid}/resurse").json()
    amf = next(s for s in res["sali"] if s["nume"] == "Amf.501")
    assert amf["categorie"] == "amfiteatru" and amf["categorie_setata"] is None
    assert client.put(f"/api/admin/generator/sali/{amf['id']}", json={"nr_locuri": 150, "corp": "A"}).json()["ok"]
    n = client.post(f"/api/admin/generator/{pid}/grupe/studenti", json={"grupa": 28, "semigrupa": 14}).json()
    assert n["actualizate"] > 0
    prof = res["profesori"][0]
    ore = [{"zi": "Luni", "ora": 8, "stare": "indisponibil"}, {"zi": "Marti", "ora": 10, "stare": "preferat"}]
    assert client.put(f"/api/admin/generator/{pid}/disponibilitate/{prof['id']}", json={"ore": ore}).json() == {"ore": 2}
    assert len(client.get(f"/api/admin/generator/{pid}/disponibilitate/{prof['id']}").json()["ore"]) == 2

    stare = client.get(f"/api/admin/generator/{pid}/stare").json()
    assert stare["cerinte"] == rez["activitati"]
    assert not [c for c in stare["preverificari"] if c["nivel"] == "eroare"]

    # o rulare: intră în coadă, worker-ul o execută pe aceeași bază
    r = client.post(f"/api/admin/generator/{pid}/rulari", json={"config": {"timp": 10, "fire": 2}}).json()
    assert r["stare"] == "in_asteptare"
    Local = sessionmaker(bind=db_engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "sesiune", lambda: _Ctx(Local()))
    assert worker.ia_rulare() == r["id"]
    worker.executa(r["id"])
    r = client.get(f"/api/admin/generator/rulari/{r['id']}").json()
    assert r["stare"] == "terminata", r["rezultat"]
    vid = r["id_varianta_rezultat"]
    v = client.get(f"/api/admin/generator/variante/{vid}").json()
    assert v["valida"] and v["plasari"]

    # mutarea unei activități: întâi doar verificare, apoi salvare cu blocare
    p0 = v["plasari"][0]
    zi = "Vineri" if p0["zi"] != "Vineri" else "Joi"
    sim = client.put(
        f"/api/admin/generator/variante/{vid}/plasari/{p0['id']}",
        json={"zi": zi, "ora": 18, "paritate": p0["paritate"], "id_sala": p0["id_sala"], "doar_verifica": True},
    ).json()
    assert not sim["salvat"]
    assert client.get(f"/api/admin/generator/variante/{vid}").json()["plasari"][0]["zi"] == p0["zi"]
    blocat = client.put(
        f"/api/admin/generator/variante/{vid}/plasari/{p0['id']}",
        json={"zi": p0["zi"], "ora": p0["ora"], "paritate": p0["paritate"], "id_sala": p0["id_sala"], "blocat_timp": True},
    ).json()
    assert blocat["salvat"] and blocat["dupa"]["valida"]

    # re-optimizare pe o vecinătate: activitatea blocată nu se mișcă
    r2 = client.post(
        f"/api/admin/generator/{pid}/rulari",
        json={"fel": "reoptimizare", "id_varianta_baza": vid, "config": {"timp": 10, "fire": 2, "vecinatate": {"fel": "tot"}}},
    ).json()
    assert worker.ia_rulare() == r2["id"]
    worker.executa(r2["id"])
    r2 = client.get(f"/api/admin/generator/rulari/{r2['id']}").json()
    assert r2["stare"] == "terminata", r2["rezultat"]
    v2 = client.get(f"/api/admin/generator/variante/{r2['id_varianta_rezultat']}").json()
    p0b = next(p for p in v2["plasari"] if p["id"] == p0["id"])
    assert (p0b["zi"], p0b["ora"], p0b["blocat_timp"]) == (p0["zi"], p0["ora"], True)

    # publicarea înlocuiește orarul public
    pub = client.post(f"/api/admin/generator/variante/{vid}/publica").json()
    assert pub["ore_inserate"] == len(v["plasari"])
    client.cookies.clear()
    assert client.get("/api/orar/optiuni").status_code == 200


class _Ctx:
    def __init__(self, s):
        self.s = s

    def __enter__(self):
        return self.s

    def __exit__(self, *a):
        self.s.close()

    def __getattr__(self, k):
        return getattr(self.s, k)


def test_fara_admin(client, cookie_student):
    from app.auth import COOKIE_NAME

    client.cookies.set(COOKIE_NAME, cookie_student)
    assert client.get("/api/admin/generator/perioade").status_code == 403
