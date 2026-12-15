"""Mai mulți profesori la aceeași activitate: „A / B” din orar, „1-7 A, 8-14 B” în generator."""
from __future__ import annotations

from dataclasses import replace

import pytest
from ortools.sat.python import cp_model

from app.domain.coprofesori import masti_echipa, separa_nume, text_saptamani
from app.generator.constructiv import construieste
from app.generator.instanta import Plasare
from app.generator.model import ModelOrar
from app.generator.verificare import evalueaza

from .test_generator import TOT, _rezolva, act, instanta

G = "/api/admin/generator"
S1_7 = frozenset(range(1, 8))
S8_14 = frozenset(range(8, 15))


def test_separa_nume_si_saptamani():
    assert separa_nume("Popa A / Radu B") == [("Popa A", None), ("Radu B", None)]
    assert separa_nume(" Popa A (1-7) /Radu B [sapt 8-14] / ") == [("Popa A", "sapt 1-7"), ("Radu B", "sapt 8-14")]
    assert separa_nume("Stan F") == [("Stan F", None)]
    assert separa_nume("") == []
    assert text_saptamani("8-14") == "sapt 8-14"
    assert text_saptamani(" sapt. 1-7, 9 ") == "sapt 1-7,9"
    assert text_saptamani("") is None
    with pytest.raises(ValueError):
        text_saptamani("primele")


def test_masti_echipa():
    # cu săptămâni: B ia 8-14, titularul rămâne cu restul
    assert masti_echipa(TOT, 1, [(2, "sapt 8-14")]) == ((1, S1_7), (2, S8_14))
    # fără săptămâni: predau împreună, amândoi toată masca
    assert masti_echipa(TOT, 1, [(2, None)]) == ((1, TOT), (2, TOT))
    # un singur profesor: nimic special
    assert masti_echipa(TOT, 1, []) == ()
    # săptămânile se taie la masca activității
    assert masti_echipa(S1_7, 1, [(2, "sapt 5-10")]) == ((1, frozenset(range(1, 5))), (2, frozenset(range(5, 8))))


def _impartit(i, *, atomi, titular, altul, sapt, **kw):
    a = act(i, atomi=atomi, prof=titular, **kw)
    return replace(a, echipa=masti_echipa(a.masca, titular, [(altul, sapt)]))


def test_verificatorul_tine_cont_de_saptamanile_fiecarui_profesor():
    # X: 10 predă 1-7, 11 predă 8-14; Y: 11 în 1-7 → același slot e permis
    x = _impartit(1, atomi=[1], titular=10, altul=11, sapt="sapt 8-14")
    y = act(2, atomi=[2], prof=11, masca=S1_7)
    inst = instanta([x, y])
    ev = evalueaza(inst, {1: Plasare(0, 8, None, 100), 2: Plasare(0, 8, None, 101)})
    assert ev.valida, ev.incalcari
    # Z: 11 în 8-14 se ciocnește cu partea lui din X
    z = act(3, atomi=[2], prof=11, masca=S8_14)
    ev = evalueaza(instanta([x, z]), {1: Plasare(0, 8, None, 100), 3: Plasare(0, 8, None, 101)})
    assert any(i.fel == "profesori" for i in ev.incalcari)
    # predare împreună: amândoi ocupați toată masca
    w = _impartit(4, atomi=[1], titular=10, altul=11, sapt=None)
    ev = evalueaza(instanta([w, y]), {4: Plasare(0, 8, None, 100), 2: Plasare(0, 8, None, 101)})
    assert any(i.fel == "profesori" for i in ev.incalcari)


def test_solverul_si_euristica_folosesc_saptamanile_profesorilor():
    # profesorul 10 e liber doar luni 8-10; X îl are în 1-7, Y în 8-14 → încap amândouă acolo
    liber = {(0, 8), (0, 9)}
    ind = {10: [(d, h) for d in range(5) for h in range(8, 20) if (d, h) not in liber]}
    x = _impartit(1, atomi=[1], titular=10, altul=11, sapt="sapt 8-14")
    y = act(2, atomi=[2], prof=10, masca=S8_14)
    inst = instanta([x, y], indisponibil=ind)
    model = ModelOrar(inst, cu_sali=True)
    st, s = _rezolva(model, 20)
    assert st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    plasari = model.plasari(s.BooleanValue)
    assert plasari[1].timp()[:2] == plasari[2].timp()[:2] == (0, 8)
    assert evalueaza(inst, plasari).valida
    sol, neplasate = construieste(inst)
    assert not neplasate and evalueaza(inst, sol, cu_sali=False).valida
    # disponibilitatea celuilalt profesor contează și ea
    ind[11] = [(0, 8), (0, 9)]
    inst = instanta([x, y], indisponibil=ind)
    assert not inst.disponibil(x, 0, 8)
    assert set(inst.ore_indisponibile(x, 0, 8)) == {11}


CSV = """formatiune,zi,ore,profesor,materie,tip,frecventa,saptamani,semigrupa,sala,tinte
INFO Grupa 141,Luni,10-12,Popa A / Radu B (8-14),StructDate,seminar,,,,S-214,
INFO Grupa 142,Luni,12-14,Radu B / Stan F,BD,seminar,,,,S-214,
INFO Grupa 142,Marti,10-12,Stan F,POO,seminar,,,,S-214,
"""


def test_import_separa_profesorii_si_ajung_in_generator(client):
    r = client.post(
        "/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "1"},
        files={"fisier": ("o.csv", CSV.encode(), "text/csv")},
    )
    assert r.status_code == 200, r.text
    pid = next(p["id"] for p in client.get(f"{G}/perioade").json() if p["ore"])

    profi = {p["nume"]: p["slug"] for p in client.get("/api/orar/optiuni").json()["profesori"]}
    assert set(profi) == {"Popa A", "Radu B", "Stan F"}
    radu = client.get(f"/api/orar/profesor/{profi['Radu B']}").json()["activitati"]
    assert {a["materie"] for a in radu} == {"StructDate", "BD"}
    sd = next(a for a in radu if a["materie"] == "StructDate")
    assert sd["profesor"] == "Popa A / Radu B"
    assert [(p["nume"], p["saptamani"]) for p in sd["profesori"]] == [("Popa A", None), ("Radu B", "sapt 8-14")]

    # preluarea în generator păstrează ceilalți profesori; varianta „Orarul actual” e validă
    rez = client.post(f"{G}/{pid}/preia").json()
    cer = {c["materie"]: c for c in client.get(f"{G}/{pid}/cerinte").json()}
    assert [(c["nume"], c["saptamani"]) for c in cer["StructDate"]["coprofesori"]] == [("Radu B", "sapt 8-14")]
    assert [c["nume"] for c in cer["BD"]["coprofesori"]] == ["Stan F"]
    assert rez["incalcari"] == 0

    # editare: Stan F doar în săptămânile 1-7 la BD; fără titular nu se pot pune alții
    bd = cer["BD"]
    stan = cer["BD"]["coprofesori"][0]["id_profesor"]
    ok = client.put(f"{G}/cerinte/{bd['id']}", json={"coprofesori": [{"id_profesor": stan, "saptamani": "1-7"}]})
    assert ok.status_code == 200, ok.text
    assert client.put(f"{G}/cerinte/{bd['id']}", json={"coprofesori": [{"id_profesor": stan, "saptamani": "x"}]}).status_code == 422
    assert client.put(f"{G}/cerinte/{bd['id']}", json={"coprofesori": [{"id_profesor": bd["id_profesor"]}]}).status_code == 422
    bd = next(c for c in client.get(f"{G}/{pid}/cerinte").json() if c["materie"] == "BD")
    assert [(c["nume"], c["saptamani"]) for c in bd["coprofesori"]] == [("Stan F", "sapt 1-7")]
    # fără titular, ceilalți dispar
    client.put(f"{G}/cerinte/{bd['id']}", json={"id_profesor": None})
    bd = next(c for c in client.get(f"{G}/{pid}/cerinte").json() if c["materie"] == "BD")
    assert bd["coprofesori"] == []

    # publicarea duce ceilalți profesori înapoi în orar
    pub = client.post(f"{G}/variante/{rez['id_varianta']}/publica")
    assert pub.status_code == 200, pub.text
    radu = client.get(f"/api/orar/profesor/{profi['Radu B']}").json()["activitati"]
    assert [a["materie"] for a in radu] == ["StructDate"]


def test_linie_de_plan_cu_doi_profesori_pe_saptamani(client):
    pid = client.post(f"{G}/campanii", json={"an": "2027-2028", "semestru": 1}).json()["id_perioada"]
    seria = client.post(
        f"{G}/{pid}/structura/serie", json={"specializare": "INFO", "serie": "14", "grupe": 2}
    ).json()["id_serie"]
    mat = client.post(f"{G}/nomenclator/materii", json={"nume": "Analiza"}).json()["id"]
    a, b = (client.post(f"{G}/nomenclator/profesori", json={"nume": n}).json()["id"] for n in ("Prim A", "Secund B"))
    linie = {"id_materie": mat, "id_formatiune": seria, "tip": "curs", "nivel": "formatiune", "durata": 2,
             "id_profesor": a, "coprofesori": [{"id_profesor": b, "saptamani": "8-14"}]}
    r = client.post(f"{G}/{pid}/plan", json=linie)
    assert r.status_code == 200, r.text
    assert client.post(f"{G}/{pid}/plan", json={**linie, "id_profesor": None, "echipa": [{"id_profesor": a}]}).status_code == 422
    plan = client.get(f"{G}/{pid}/plan").json()
    assert [(c["nume"], c["saptamani"]) for c in plan[0]["coprofesori"]] == [("Secund B", "sapt 8-14")]

    client.post(f"{G}/{pid}/plan/expandeaza")
    cer = client.get(f"{G}/{pid}/cerinte").json()
    assert len(cer) == 1 and cer[0]["id_profesor"] == a
    assert [(c["nume"], c["saptamani"]) for c in cer[0]["coprofesori"]] == [("Secund B", "sapt 8-14")]
    res = {p["nume"] for p in client.get(f"{G}/{pid}/resurse").json()["profesori"]}
    assert {"Prim A", "Secund B"} <= res

    # linia e sursa: scoaterea celuilalt profesor din linie îl scoate și din activitate
    client.put(f"{G}/plan/{plan[0]['id']}", json={**linie, "coprofesori": []})
    client.post(f"{G}/{pid}/plan/expandeaza")
    assert client.get(f"{G}/{pid}/cerinte").json()[0]["coprofesori"] == []
    # un profesor folosit doar ca „al doilea” nu se poate șterge
    client.put(f"{G}/plan/{plan[0]['id']}", json=linie)
    assert client.delete(f"{G}/nomenclator/profesori/{b}").status_code == 409

    # campania următoare copiază și ceilalți profesori
    nou = client.post(
        f"{G}/campanii", json={"an": "2027-2028", "semestru": 2, "id_sursa": pid, "parti": ["cerinte"]}
    ).json()["id_perioada"]
    assert [c["nume"] for c in client.get(f"{G}/{nou}/plan").json()[0]["coprofesori"]] == ["Secund B"]
