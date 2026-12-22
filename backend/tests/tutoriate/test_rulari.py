"""#31: rularea planificării în worker, cu progres; rezultatul rămâne după reîncărcare."""
from __future__ import annotations

import pytest
from sqlalchemy.orm import sessionmaker

from app.tutoriate import worker

from .conftest import URL, ca
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401


class _Ctx:
    def __init__(self, s):
        self.s = s

    def __enter__(self):
        return self.s

    def __exit__(self, *a):
        self.s.close()


@pytest.fixture
def selectie(client, db, db_engine, fa_cookie, orar, recrutare, monkeypatch):  # noqa: F811
    """Doi tutori acceptați: unul alocat pe ProgAlgo, celălalt pe Analiza; campania în selecție."""
    p1, p2 = recrutare["pozitii"]
    ids = []
    for grupa, poz in (("Grupa 231", p1), ("Grupa 231", p2)):
        _student(client, db, fa_cookie, orar, grupa=grupa, sub=f"tutor{poz}")
        a = client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": poz}]))
        ids.append((a.json()["id"], poz))
    ca(client, fa_cookie(True, sub="admin"))
    for aid, poz in ids:
        client.put(f"{URL}/aplicatii/{aid}", json={"stare": "acceptat"})
        client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [poz]})
    assert client.post(f"{URL}/campanie/{recrutare['campanie']}/stare", json={"stare": "selectie_si_planificare"}).status_code == 200
    Local = sessionmaker(bind=db_engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "sesiune", lambda: _Ctx(Local()))
    return recrutare


def test_rularea_trece_prin_worker_si_rezultatul_ramane(client, selectie):
    cid = selectie["campanie"]
    r = client.post(f"{URL}/planificare", json={"id_campanie": cid, "limita_secunde": 10}).json()
    assert (r["stare"], r["rezultat"]) == ("in_asteptare", None)
    assert worker.ia_rulare() == r["id"]
    worker.executa(r["id"])
    r = client.get(f"{URL}/planificare/{r['id']}").json()
    assert (r["stare"], r["progres"]) == ("terminata", 100)
    rez = r["rezultat"]
    assert rez["fezabil"], rez["mesaj"]
    assert sorted(x["materie"] for x in rez["sedinte"]) == ["Analiza", "ProgAlgo"]
    assert {a["materie"] for a in rez["acoperire"]} == {"Analiza", "ProgAlgo"}
    # după reîncărcarea paginii: ultima rulare a campaniei
    assert client.get(f"{URL}/campanie/{cid}/planificare").json()["id"] == r["id"]
    assert client.get("/api/admin/overview").json()["tutoriate"]["de_gestionat"] == 0


def test_o_rulare_pornita_de_doua_ori_nu_se_dubleaza(client, selectie):
    corp = {"id_campanie": selectie["campanie"], "limita_secunde": 10}
    a = client.post(f"{URL}/planificare", json=corp).json()
    b = client.post(f"{URL}/planificare", json=corp).json()
    assert a["id"] == b["id"]


def test_anularea_inainte_de_pornire(client, selectie):
    r = client.post(f"{URL}/planificare", json={"id_campanie": selectie["campanie"]}).json()
    assert client.post(f"{URL}/planificare/{r['id']}/anuleaza").json()["stare"] == "anulata"
    assert worker.ia_rulare() is None


def test_pozitiile_fara_tutor_cer_confirmare(client, selectie, orar):
    cid = selectie["campanie"]
    # o poziție nouă, fără tutori
    client.post(f"{URL}/campanie/{cid}/pozitii", json={"id_materie": orar.materii["BD"].id_materie, "specializare": "INFO", "an_studiu": 2})
    r = client.post(f"{URL}/planificare", json={"id_campanie": cid})
    assert r.status_code == 422 and "BD" in r.json()["detail"]
    assert client.post(f"{URL}/planificare", json={"id_campanie": cid, "confirmat": True}).status_code == 200


def test_planificarea_cere_etapa_de_selectie(client, recrutare):  # noqa: F811
    r = client.post(f"{URL}/planificare", json={"id_campanie": recrutare["campanie"]})
    assert r.status_code == 422


def test_o_eroare_la_incarcare_lasa_rularea_esuata(client, selectie, monkeypatch):
    r = client.post(f"{URL}/planificare", json={"id_campanie": selectie["campanie"]}).json()
    assert worker.ia_rulare() == r["id"]

    def rupt(*_a, **_k):
        raise RuntimeError("date stricate")

    monkeypatch.setattr(worker, "incarca_instanta", rupt)
    worker.executa(r["id"])
    r = client.get(f"{URL}/planificare/{r['id']}").json()
    assert r["stare"] == "esuata" and "date stricate" in r["mesaj"]


def test_anularea_unei_rulari_pornite_doar_semnaleaza(client, selectie):
    r = client.post(f"{URL}/planificare", json={"id_campanie": selectie["campanie"]}).json()
    assert worker.ia_rulare() == r["id"]
    a = client.post(f"{URL}/planificare/{r['id']}/anuleaza").json()
    assert a["stare"] == "ruleaza"
    worker.executa(r["id"])
    assert client.get(f"{URL}/planificare/{r['id']}").json()["stare"] == "anulata"
