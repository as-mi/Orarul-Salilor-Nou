"""„Orarul meu” personalizat pe cont: ore scoase, ore adăugate din alte grupe, exportul lui."""
from __future__ import annotations

import pytest

from app.auth import COOKIE_NAME
from app.db.models import AbonamentCalendar
from app.domain.personalizare import cheie
from app.public import orar_meu

from .test_export import _evenimente, _materie, _structura
from .test_import import CSV
from .test_orar_public import _incarca

BD_142 = "INFO Grupa 142,Marti,18-20,Stan F,BD,Lab,SP,,Gr_2,L.410,"


def _reimporta(client, fa_cookie, csv: str) -> None:
    cont = client.cookies.get(COOKIE_NAME)
    client.cookies.set(COOKIE_NAME, fa_cookie(True))
    r = client.post(
        "/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "1"},
        files={"fisier": ("o.csv", csv.encode(), "text/csv")},
    )
    assert r.status_code == 200, r.text
    client.cookies.set(COOKIE_NAME, cont)


@pytest.fixture
def ana(client, fa_cookie):
    """Un student cu grupa 141 salvată pe cont, peste orarul din `test_import.CSV`."""
    _incarca(client)
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="ana", email="ana@asmi.ro"))
    assert client.put("/api/eu/grupa", json={"slug": "grupa-141"}).status_code == 200
    return client


def _cheie_din(client, slug: str, materie: str) -> str:
    orar = client.get(f"/api/orar/grupa/{slug}").json()
    return cheie(next(a for a in orar["activitati"] if a["materie"] == materie))


def _materii(orar: dict) -> list[str]:
    """Materiile care se văd (fără orele scoase)."""
    return sorted(a["materie"] for a in orar["activitati"] if not a["ascunsa"])


def test_fara_cont_401(client):
    client.cookies.clear()
    assert client.get("/api/eu/orar").status_code == 401
    assert client.put("/api/eu/orar/ascunse", json={}).status_code == 401
    assert client.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": "x"}).status_code == 401
    assert client.delete("/api/eu/orar/adaugate/1").status_code == 401


def test_fara_grupa_aleasa(client, fa_cookie):
    _incarca(client)
    client.cookies.set(COOKIE_NAME, fa_cookie(False, sub="fara-grupa", email="fg@asmi.ro"))
    assert client.get("/api/eu/orar").json() == {"grupa": None}


def test_scoate_si_repune_orice_ora(ana):
    orar = ana.get("/api/eu/orar").json()
    assert orar["grupa"] == {"slug": "grupa-141", "nume": "Grupa 141"}
    assert "StructDate" in _materii(orar) and orar["lipsa"] == []

    # StructDate nu e dintr-un pachet: pe orarul public nu se poate ascunde, în „Orarul meu” da
    k = _cheie_din(ana, "grupa-141", "StructDate")
    orar = ana.put("/api/eu/orar/ascunse", json={"ascunse": [k, k]}).json()
    assert orar["ascunse"] == [k]
    assert next(a for a in orar["activitati"] if a["materie"] == "StructDate")["ascunsa"] is True
    assert "StructDate" not in _materii(orar)

    orar = ana.put("/api/eu/orar/ascunse", json={"ascunse": []}).json()
    assert "StructDate" in _materii(orar)


def test_adauga_ora_din_alta_grupa_urmeaza_orarul_oficial(ana, fa_cookie):
    k = _cheie_din(ana, "grupa-142", "BD")
    orar = ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": k}).json()
    bd = [a for a in orar["activitati"] if a["materie"] == "BD"]
    adaugata = next(a for a in bd if a.get("adaugata"))
    assert adaugata["adaugata"]["sursa"] == "Grupa 142" and adaugata["semigrupa"] == "Gr_2"
    assert adaugata["sala"] == "L.410"
    assert len(bd) == 2  # laboratorul propriu (Gr_1) + cel adăugat

    # adăugată de două ori: tot o dată
    orar = ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": k}).json()
    assert len([a for a in orar["activitati"] if a.get("adaugata")]) == 1

    # cursul comun al grupelor 141 și 142 e deja în orar: nu apare de două ori
    curs = _cheie_din(ana, "grupa-142", "Geom&AlgLin")
    orar = ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": curs}).json()
    assert _materii(orar).count("Geom&AlgLin") == 1

    # laboratorul sursei se mută în altă sală: ora adăugată o urmează
    _reimporta(ana, fa_cookie, CSV.replace(BD_142, BD_142.replace("L.410", "L-411")))
    orar = ana.get("/api/eu/orar").json()
    assert next(a for a in orar["activitati"] if a.get("adaugata") and a["materie"] == "BD")["sala"] == "L.411"
    assert orar["lipsa"] == []

    # se mută în altă zi: nu se mai găsește → avertisment, cu eticheta de la adăugare
    _reimporta(ana, fa_cookie, CSV.replace(BD_142, BD_142.replace("Marti", "Miercuri")))
    orar = ana.get("/api/eu/orar").json()
    assert not any(a.get("adaugata") and a["materie"] == "BD" for a in orar["activitati"])
    assert [x["eticheta"] for x in orar["lipsa"]] == ["BD Lab · Marti 18:00–20:00 · Grupa 142"]

    # scoasă de tot
    orar = ana.delete(f"/api/eu/orar/adaugate/{orar['lipsa'][0]['id']}").json()
    assert orar["lipsa"] == []


def test_validarea_adaugarii(ana, fa_cookie, monkeypatch):
    k = _cheie_din(ana, "grupa-142", "BD")
    assert ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": "nu|exista"}).status_code == 404
    assert ana.post("/api/eu/orar/adaugate", json={"slug": "nu-exista", "cheie": k}).status_code == 404
    assert ana.put("/api/eu/orar/ascunse", json={"ascunse": ["x" * 301]}).status_code == 422

    monkeypatch.setattr(orar_meu, "MAX_ADAUGATE", 1)
    orar = ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": k}).json()
    curs = _cheie_din(ana, "grupa-142", "Geom&AlgLin")
    assert ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": curs}).status_code == 422

    # ora altui cont nu se poate șterge
    id_ora = next(a for a in orar["activitati"] if a.get("adaugata"))["adaugata"]["id"]
    ana.cookies.set(COOKIE_NAME, fa_cookie(False, sub="altcineva", email="alt@asmi.ro"))
    assert ana.delete(f"/api/eu/orar/adaugate/{id_ora}").status_code == 404


def test_exportul_orarului_meu(ana, db):
    _structura(db)
    ana.post("/api/eu/orar/adaugate", json={"slug": "grupa-142", "cheie": _cheie_din(ana, "grupa-142", "BD")})
    ana.put("/api/eu/orar/ascunse", json={"ascunse": [_cheie_din(ana, "grupa-141", "StructDate")]})

    r = ana.post("/api/export/calendar", json={"context": "meu"})
    assert r.status_code == 200, r.text
    assert "X-WR-CALNAME:Orarul meu · Orarul Sălilor ASMI" in r.text
    ev = _evenimente(r.text)
    assert not _materie(ev, "StructDate")
    adaugate = [e for e in _materie(ev, "BD") if "Adăugată din Grupa 142" in e["DESCRIPTION"]]
    assert adaugate and all("săptămânile pare" in e["DESCRIPTION"] for e in adaugate)

    # un singur abonament pe cont, oricum s-ar personaliza; feed-ul urmează contul
    ab = ana.post("/api/export/abonamente", json={"context": "meu"}).json()
    ana.put("/api/eu/orar/ascunse", json={"ascunse": []})
    assert ana.post("/api/export/abonamente", json={"context": "meu"}).json()["url"] == ab["url"]
    assert db.query(AbonamentCalendar).count() == 1

    ana.cookies.clear()  # Google citește feed-ul fără cookie
    feed = ana.get("/api/export/abonamente/" + ab["url"].rsplit("/", 1)[1])
    assert feed.status_code == 200
    assert _materie(_evenimente(feed.text), "StructDate")  # repusă după abonare

    assert ana.post("/api/export/calendar", json={"context": "meu"}).status_code == 401
    assert ana.post("/api/export/abonamente", json={"context": "meu"}).status_code == 401
