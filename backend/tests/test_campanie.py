"""Campaniile: campania nouă cu refolosire modulară, structura fără dubluri, planul cu echipe,
repartizarea profesorilor, disponibilitatea din CSV și o rulare pe campania nouă."""
from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.models import Activitate, ActivitateGrupa, Grupa
from app.generator import worker

from .test_generator_api import _Ctx
from .test_orar_public import _incarca

G = "/api/admin/generator"


def _sursa(client) -> int:
    return next(p["id"] for p in client.get(f"{G}/perioade").json() if p["ore"])


def _nom(client, fel: str, nume: str) -> int:
    return client.post(f"{G}/nomenclator/{fel}", json={"nume": nume}).json()["id"]


def test_campanie_fara_nimic_si_validari(client):
    r = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 1})
    assert r.status_code == 200 and r.json()["creata"]
    pid = r.json()["id_perioada"]
    assert client.get(f"{G}/{pid}/structura").json()["noduri"] == []
    assert client.post(f"{G}/campanii", json={"an": "2027", "semestru": 1}).status_code == 422
    assert client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 2, "parti": ["structura"]}).status_code == 422
    # perioada existentă (fără plan) e refolosită, nu dublată
    r2 = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 1}).json()
    assert r2["id_perioada"] == pid and not r2["creata"]


def test_campanie_din_orarul_trecut(client, db):
    _incarca(client)
    src = _sursa(client)
    toate = ["structura", "cerinte", "disponibilitate", "setari"]
    surse = client.get(f"{G}/campanii/surse").json()
    assert surse["parti"] == toate
    # o disponibilitate în sursă, ca s-o vedem copiată
    prof = client.get(f"{G}/nomenclator/profesori", params={"q": "Stan F"}).json()[0]
    client.put(f"{G}/{src}/disponibilitate/{prof['id']}", json={"ore": [{"zi": "Luni", "ora": 8, "stare": "indisponibil"}]})

    r = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 1, "id_sursa": src, "parti": toate})
    assert r.status_code == 200, r.text
    rap = r.json()
    nou = rap["id_perioada"]
    assert rap["structura"]["create"] > 0 and rap["cerinte"]["fel"] == "dedus"
    assert rap["disponibilitate"]["profesori"] == 1 and not rap["setari"]["copiate"]
    vechi = {g.slug for g in db.scalars(select(Grupa).where(Grupa.an_universitar == "2026-2027"))}
    noi = {g.slug for g in db.scalars(select(Grupa).where(Grupa.an_universitar == "2027-2028"))}
    assert vechi == noi

    plan = client.get(f"{G}/{nou}/plan").json()
    pe = {(l["materie"], l["tip"]): l for l in plan}
    # cursul seriei rămâne pe serie, cu titularul lui
    c = pe[("Geom&AlgLin", "curs")]
    assert c["formatiune"] == "Seria 14" and c["profesor"] == "Stamate D" and len(c["activitati"]) == 1
    # laboratoarele BD au săptămâni diferite: rămân două linii, pe semigrupe
    bd = sorted(l["formatiune"] for l in plan if l["materie"] == "BD")
    assert bd == ["Grupa 141 Gr_1", "Grupa 142 Gr_2"]
    # seminarul doar la grupa 141 rămâne pe grupa ei
    assert pe[("StructDate", "seminar")]["formatiune"] == "Grupa 141"
    # pachetul își păstrează țintele în anul nou (formațiunile anului nou, nu ale celui vechi)
    pf = pe[("ProgFunc", "curs")]
    assert pf["tip_formatiune"] == "optional" and pf["legate"]
    ids_noi = {g.id_grupa for g in db.scalars(select(Grupa).where(Grupa.an_universitar == "2027-2028"))}
    act = db.get(Activitate, pf["activitati"][0]["id"])
    legate = set(db.scalars(select(ActivitateGrupa.id_grupa).where(ActivitateGrupa.id_activitate == act.id_activitate)))
    assert legate and legate <= ids_noi
    cer = client.get(f"{G}/{nou}/cerinte").json()
    assert cer and all(c["id_cerinta"] for c in cer)
    assert client.get(f"{G}/{nou}/disponibilitate/stare").json()["completati"] >= 1

    # copierea structurii din nou nu dublează; planul existent blochează o a doua copiere a cerințelor
    r = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 1, "id_sursa": src, "parti": ["cerinte"]})
    assert r.status_code == 422
    r = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 2, "id_sursa": nou, "parti": ["structura", "cerinte"]})
    assert r.json()["structura"]["acelasi_an"] and r.json()["cerinte"]["fel"] == "copiat"
    assert len(client.get(f"{G}/{r.json()['id_perioada']}/plan").json()) == len(plan)


CSV_SERIE = """formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,tinte
INFO Grupa 141,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501,
INFO Grupa 142,Luni,10-12,Stamate D,Geom&AlgLin,curs,,,,Amf.501,
INFO Grupa 141,Joi,8-10,Popa A,StructDate,seminar,,,,S-214,
INFO Grupa 142,Joi,10-12,Radu B,StructDate,seminar,,,,S-214,
INFO Grupa 141,Vineri,8-10,Popa A,StructDate,Lab,,,,L.410,
"""


def test_plan_dedus_pe_serie_cu_echipa(client):
    r = client.post(
        "/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "1"},
        files={"fisier": ("o.csv", CSV_SERIE.encode(), "text/csv")},
    )
    assert r.status_code == 200
    src = _sursa(client)
    rap = client.post(
        f"{G}/campanii", json={"an": "2026-2027", "semestru": 2, "id_sursa": src, "parti": ["cerinte"]}
    ).json()
    plan = client.get(f"{G}/{rap['id_perioada']}/plan").json()
    sem = next(l for l in plan if l["tip"] == "seminar")
    # seminarul pe toate grupele seriei: o linie pe serie, echipa = cei doi, fiecare la grupa lui
    assert sem["formatiune"] == "Seria 14" and sem["nivel"] == "grupa" and sem["profesor"] is None
    assert [e["nume"] for e in sem["echipa"]] == ["Popa A", "Radu B"]
    assert {a["formatiune"]: a["profesor"] for a in sem["activitati"]} == {"Grupa 141": "Popa A", "Grupa 142": "Radu B"}
    lab = next(l for l in plan if l["tip"] == "laborator")
    assert lab["formatiune"] == "Grupa 141" and lab["nivel"] == "formatiune" and lab["profesor"] == "Popa A"


def test_plan_cu_echipa_csv_si_rulare(client, db, db_engine, monkeypatch):
    _incarca(client)
    src = _sursa(client)
    pid = client.post(f"{G}/campanii", json={"an": "2026-2027", "semestru": 2}).json()["id_perioada"]
    assert pid != src

    # structura: seria 15 cu 4 grupe, de două ori (a doua oară nu creează nimic)
    s = client.post(f"{G}/{pid}/structura/serie", json={"specializare": "INFO", "serie": "15", "grupe": 4, "nr_studenti": 25}).json()
    assert s["create"] == 5  # specializarea INFO exista deja
    assert client.post(f"{G}/{pid}/structura/serie", json={"specializare": "INFO", "serie": "15", "grupe": 4}).json()["create"] == 0
    seria = s["id_serie"]

    # nomenclatoarele: fără dubluri
    poo = _nom(client, "materii", "POO")
    dup = client.post(f"{G}/nomenclator/materii", json={"nume": "poo"}).json()
    assert dup["existent"] and dup["id"] == poo
    x, y, z, w = (_nom(client, "profesori", n) for n in ("Titular X", "Asist Y", "Lector Z", "Doctor W"))
    assert client.post(f"{G}/nomenclator/profesori", json={"nume": "X Titular"}).json()["id"] == x

    curs = {"id_materie": poo, "id_formatiune": seria, "tip": "curs", "nivel": "formatiune", "durata": 2, "id_profesor": x}
    lab = {"id_materie": poo, "id_formatiune": seria, "tip": "laborator", "nivel": "grupa", "durata": 2,
           "echipa": [{"id_profesor": y}, {"id_profesor": z}, {"id_profesor": w}]}
    sem = {**lab, "tip": "seminar", "durata": 1}
    assert client.post(f"{G}/{pid}/plan", json={**lab, "echipa": []}).status_code == 422
    ids = [client.post(f"{G}/{pid}/plan", json=b).json()["id"] for b in (curs, lab, sem)]

    # fără repartizare, rularea e refuzată
    e = client.post(f"{G}/{pid}/plan/expandeaza").json()
    assert e["create"] == 9 and e["fara_profesor"] == 8
    assert client.post(f"{G}/{pid}/rulari", json={}).status_code == 409

    rep = client.post(f"{G}/{pid}/plan/repartizeaza", json={"doar_goale": True}).json()
    assert rep["repartizate"] == 8 and not rep["neatribuite"]
    plan = {l["id"]: l for l in client.get(f"{G}/{pid}/plan").json()}
    labs = {a["formatiune"]: a["id_profesor"] for a in plan[ids[1]]["activitati"]}
    seminarii = {a["formatiune"]: a["id_profesor"] for a in plan[ids[2]]["activitati"]}
    assert sorted(Counter(labs.values()).values()) == [1, 1, 2]
    assert labs == seminarii  # același om la laborator și seminar
    assert {a["id_profesor"] for a in plan[ids[0]]["activitati"]} == {x}

    # expandarea repetată păstrează activitățile și profesorii
    inainte = {a.id_activitate: a.id_profesor for a in db.scalars(select(Activitate).where(Activitate.id_perioada == pid))}
    assert client.post(f"{G}/{pid}/plan/expandeaza").json()["create"] == 0
    db.expire_all()
    assert {a.id_activitate: a.id_profesor for a in db.scalars(select(Activitate).where(Activitate.id_perioada == pid))} == inainte

    # un profesor ales de mână nu mai e schimbat de repartizarea completă
    a0 = plan[ids[1]]["activitati"][0]
    client.put(f"{G}/cerinte/{a0['id']}", json={"id_profesor": x})
    client.post(f"{G}/{pid}/plan/repartizeaza", json={"doar_goale": False})
    db.expire_all()
    assert db.get(Activitate, a0["id"]).id_profesor == x and db.get(Activitate, a0["id"]).profesor_fixat

    # curs comun cu altă serie: participă și seria 14
    s14 = next(n["id"] for n in client.get(f"{G}/{pid}/structura").json()["noduri"] if n["nume"] == "Seria 14")
    assert client.put(f"{G}/plan/{ids[0]}", json={**curs, "legate": [s14]}).status_code == 200
    client.post(f"{G}/{pid}/plan/expandeaza")
    l0 = next(l for l in client.get(f"{G}/{pid}/plan").json() if l["id"] == ids[0])
    assert [g["nume"] for g in l0["legate"]] == ["Seria 14"]
    a_curs = l0["activitati"][0]["id"]
    assert set(db.scalars(select(ActivitateGrupa.id_grupa).where(ActivitateGrupa.id_activitate == a_curs))) == {s14}
    assert client.put(f"{G}/plan/{ids[0]}", json={**curs, "legate": []}).status_code == 200
    client.post(f"{G}/{pid}/plan/expandeaza")
    assert not list(db.scalars(select(ActivitateGrupa.id_grupa).where(ActivitateGrupa.id_activitate == a_curs)))

    # nivel semigrupa: o grupă fără semigrupe primește o singură activitate
    lab_sg = client.put(f"{G}/plan/{ids[1]}", json={**lab, "nivel": "semigrupa"})
    assert lab_sg.status_code == 200
    assert client.post(f"{G}/{pid}/plan/expandeaza").json()["sterse"] == 0

    # disponibilitatea din CSV, parțial: doar profesorii din fișier
    client.put(f"{G}/{pid}/disponibilitate/{w}", json={"ore": [{"zi": "Joi", "ora": 8, "stare": "indisponibil"}]})
    csv = (
        "profesor;zi;de_la;pana_la;stare\n"
        "Y Asist;Luni;8;12;\n"
        "Lector Z;Marti;8;10;preferat\n"
        "Doctor W;Vineri;8;20;\n"
        "Nimeni Altcineva;Luni;8;9;\n"
    )
    f = {"fisier": ("d.csv", csv.encode(), "text/csv")}
    prev = client.post(f"{G}/{pid}/disponibilitate/csv/previzualizare", files=f).json()
    assert prev["valid"] and [n["nume"] for n in prev["necunoscuti"]] == ["Nimeni Altcineva"]
    act = {p["nume"]: p["actiune"] for p in prev["profesori"]}
    assert act == {"Asist Y": "nou", "Lector Z": "nou", "Doctor W": "sarit"}
    rez = client.post(f"{G}/{pid}/disponibilitate/csv/aplica", files=f).json()
    assert rez["profesori"] == 2 and rez["sariti"] == 1
    assert len(client.get(f"{G}/{pid}/disponibilitate/{y}").json()["ore"]) == 4
    assert len(client.get(f"{G}/{pid}/disponibilitate/{w}").json()["ore"]) == 1  # completat de admin, păstrat
    rez = client.post(f"{G}/{pid}/disponibilitate/csv/aplica", files=f, data={"suprascrie": "true"}).json()
    assert rez["profesori"] == 3
    assert len(client.get(f"{G}/{pid}/disponibilitate/{w}").json()["ore"]) == 12
    stare = {p["nume"]: p["sursa"] for p in client.get(f"{G}/{pid}/disponibilitate/stare").json()["profesori"]}
    assert stare["Asist Y"] == "csv" and stare["Titular X"] is None
    rau = client.post(
        f"{G}/{pid}/disponibilitate/csv/aplica", files={"fisier": ("d.csv", b"profesor;zi;de_la;pana_la\nY;Duminica;8;9\n")}
    )
    assert rau.status_code == 422

    # un import CSV al orarului nu șterge formațiunile campaniei
    _incarca(client)
    assert db.get(Grupa, seria) is not None

    # rularea pe campania nouă
    r = client.post(f"{G}/{pid}/rulari", json={"config": {"timp": 10, "fire": 2}}).json()
    Local = sessionmaker(bind=db_engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "sesiune", lambda: _Ctx(Local()))
    assert worker.ia_rulare() == r["id"]
    worker.executa(r["id"])
    r = client.get(f"{G}/rulari/{r['id']}").json()
    assert r["stare"] == "terminata", r["rezultat"]
    v = client.get(f"{G}/variante/{r['id_varianta_rezultat']}").json()
    assert v["valida"] and len(v["plasari"]) == 9
    # Doctor W e indisponibil vineri: nicio activitate a lui vineri
    assert all(not (p["id_profesor"] == w and p["zi"] == "Vineri") for p in v["plasari"])

    # ștergerea liniei șterge activitățile ei
    assert client.delete(f"{G}/plan/{ids[2]}").json()["activitati_sterse"] == 4
    # formațiunea folosită nu se poate șterge
    assert client.delete(f"{G}/structura/noduri/{seria}").status_code == 409
