"""#32: previzualizarea, ajustările manuale, re-rularea parțială și publicarea."""
from __future__ import annotations

from datetime import date, datetime, time

from app.db.models import Grupa, Materie, Ora, Perioada, Tutor, Tutoriat, TutoriatAnunt, TutoriatExceptie

from .conftest import URL
from .test_rulari import selectie  # noqa: F401
from .test_aplicare import recrutare  # noqa: F401
from app.tutoriate import worker


def _ruleaza(client, cid, **v):
    r = client.post(f"{URL}/planificare", json={"id_campanie": cid, "limita_secunde": 10, **v}).json()
    assert worker.ia_rulare() == r["id"]
    worker.executa(r["id"])
    return client.get(f"{URL}/planificare/{r['id']}").json()["rezultat"]


def _fixate(rez):
    return [{k: x[k] for k in ("id_pozitie", "id_tutor", "zi", "slot")} for x in rez["sedinte"]]


def test_verificarea_arata_conflictele_si_acoperirea(client, selectie):  # noqa: F811
    cid = selectie["campanie"]
    sedinte = _fixate(_ruleaza(client, cid))
    r = client.post(f"{URL}/campanie/{cid}/verifica", json={"sedinte": sedinte}).json()
    assert r["conflicte"] == [] and len(r["acoperire"]) == 2
    # mutare peste „Nu pot” (Luni 8, din aplicație) → conflict instant
    mutate = [{**sedinte[0], "zi": "Luni", "slot": 8}, *sedinte[1:]]
    r = client.post(f"{URL}/campanie/{cid}/verifica", json={"sedinte": mutate}).json()
    assert any("Nu pot" in c["motiv"] for c in r["conflicte"])


def test_rerularea_pastreaza_ce_e_fixat(client, selectie):  # noqa: F811
    cid = selectie["campanie"]
    prima = _fixate(_ruleaza(client, cid))
    fix = {**prima[0], "zi": "Vineri", "slot": 16}
    rez = _ruleaza(client, cid, fixate=[fix])
    gasita = [x for x in rez["sedinte"] if x["id_pozitie"] == fix["id_pozitie"]]
    assert (gasita[0]["zi"], gasita[0]["slot"], gasita[0]["fixata"]) == ("Vineri", 16, True)


def test_publicarea_scrie_tutoriatele_si_activeaza_campania(client, db, selectie):  # noqa: F811
    cid = selectie["campanie"]
    ocr = Tutoriat(an_univ="2026-2027", semestru=1, materie="Din OCR", zi_saptamana="Luni", ora_inceput=time(8),
                   ora_sfarsit=time(10), specializare="INFO", serii="13", creat_la=datetime.now())
    db.add(ocr)
    db.commit()
    sedinte = _fixate(_ruleaza(client, cid))
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": sedinte})
    assert r.status_code == 200, r.text
    assert (r.json()["publicate"], r.json()["campanie"]["stare"]) == (2, "activ")
    db.expire_all()
    ale_campaniei = db.query(Tutoriat).filter_by(id_campanie=cid).all()
    assert len(ale_campaniei) == 2 and all(t.id_pozitie for t in ale_campaniei)
    assert db.query(Tutor).count() == 2
    # linkul, anunțul și excepția puse de tutor rămân la re-publicare; tutoriatul din OCR nu se atinge
    ale_campaniei[0].link_github = "https://github.com/asmi/x"
    db.add(TutoriatAnunt(id_tutoriat=ale_campaniei[0].id_tutoriat, text="tema", creat_la=datetime.now()))
    db.add(TutoriatExceptie(id_tutoriat=ale_campaniei[0].id_tutoriat, data=date(2026, 12, 1), fel="anulat", motiv="x",
                            creat_la=datetime.now()))
    db.commit()
    assert client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": sedinte}).status_code == 200
    db.expire_all()
    assert db.query(Tutoriat).filter_by(id_campanie=cid).count() == 2
    assert db.query(Tutoriat).filter(Tutoriat.link_github.isnot(None)).count() == 1
    assert db.query(TutoriatAnunt).count() == 1 and db.query(TutoriatExceptie).count() == 1
    assert db.query(Tutor).count() == 2
    assert db.get(Tutoriat, ocr.id_tutoriat) is not None


def test_grupele_fara_tutoriat_se_publica_doar_cu_confirmare(client, db, selectie):  # noqa: F811
    cid = selectie["campanie"]
    sedinte = _fixate(_ruleaza(client, cid))
    # toate grupele țintă au oră în slotul ședinței ProgAlgo → 0% acoperire
    progalgo = next(x for x in sedinte if x["id_pozitie"] == selectie["pozitii"][0])
    zi, h = progalgo["zi"], progalgo["slot"]
    # o oră a seriilor 13 și 14 exact atunci
    p = db.query(Perioada).one()
    m = db.query(Materie).filter_by(nume="Analiza").one()
    for serie in ("Seria 13", "Seria 14"):
        g = db.query(Grupa).filter_by(nume=serie).one()
        db.add(Ora(id_grupa=g.id_grupa, id_materie=m.id_materie, id_perioada=p.id_perioada, zi_saptamana=zi,
                   ora_inceput=time(h), ora_sfarsit=time(h + 2)))
    db.commit()
    # verificarea le arată „de gestionat manual”; publicarea cere confirmarea lor explicită (#52)
    v = client.post(f"{URL}/campanie/{cid}/verifica", json={"sedinte": sedinte}).json()
    a = next(x for x in v["acoperire"] if x["id_pozitie"] == progalgo["id_pozitie"])
    assert a["de_gestionat"] and a["grupe_neacoperite"] and len(v["de_confirmat"]) == 1
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": sedinte})
    assert r.status_code == 422 and "Confirmă explicit" in r.json()["detail"]
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": sedinte, "confirm_de_gestionat": True})
    assert r.status_code == 200, r.text
    conf = r.json()["campanie"]["confirmare_publicare"]
    assert conf["de"] and conf["la"] and "fără tutoriat" in conf["materii"][0]


def test_materia_fara_tutoriate_se_publica_cu_confirmare(client, selectie):  # noqa: F811
    cid = selectie["campanie"]
    sedinte = _fixate(_ruleaza(client, cid))
    doar_una = [x for x in sedinte if x["id_pozitie"] == sedinte[0]["id_pozitie"]]
    v = client.post(f"{URL}/campanie/{cid}/verifica", json={"sedinte": doar_una}).json()
    assert v["conflicte"] == [] and any("0 tutoriate din 1" in m for m in v["de_confirmat"])
    assert client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": doar_una}).status_code == 422
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": doar_una, "confirm_de_gestionat": True})
    assert r.status_code == 200 and r.json()["publicate"] == 1
    # re-publicat complet: confirmarea veche dispare
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": sedinte})
    assert r.status_code == 200 and r.json()["campanie"]["confirmare_publicare"] is None


def test_publicarea_cu_conflicte_e_refuzata(client, selectie):  # noqa: F811
    cid = selectie["campanie"]
    sedinte = _fixate(_ruleaza(client, cid))
    mutate = [{**sedinte[0], "zi": "Luni", "slot": 8}, *sedinte[1:]]
    r = client.post(f"{URL}/campanie/{cid}/publica", json={"sedinte": mutate, "confirm_de_gestionat": True})
    assert r.status_code == 422 and "conflicte" in r.json()["detail"]
