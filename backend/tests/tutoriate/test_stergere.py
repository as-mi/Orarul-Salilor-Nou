"""#56: ștergerea unei campanii, cu bilanțul a ce se pierde."""
from __future__ import annotations

from datetime import datetime

from app.db.models import (
    AplicatieTutoriat, CampanieTutoriate, FormularIntrebare, PozitieTutoriat, TutoriatPlanificare, User,
)

from .conftest import URL, pozitie


def _aplicatie(db, cid: int) -> None:
    u = User(nume="Student", sso_sub=f"stergere-{cid}")
    db.add(u)
    db.flush()
    db.add(AplicatieTutoriat(id_campanie=cid, id_user=u.id, creat_la=datetime.now(), modificat_la=datetime.now()))
    db.commit()


def test_bilantul_arata_ce_se_pierde(client, db, campanie, orar):
    pozitie(client, campanie, orar, "ProgAlgo")
    _aplicatie(db, campanie)
    r = client.get(f"{URL}/campanie/{campanie}/stergere")
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["nr_pozitii"], b["nr_aplicatii"], b["nr_tutoriate"], b["nr_intrebari"]) == (1, 1, 0, 0)
    assert b["pierde_date"] is True


def test_campania_se_sterge_cu_tot_ce_tine_de_ea(client, db, campanie, orar):
    pozitie(client, campanie, orar, "ProgAlgo")
    client.post(f"{URL}/campanie/{campanie}/intrebari", json={"tip": "text", "text": "De ce?"})
    _aplicatie(db, campanie)
    r = client.delete(f"{URL}/campanie/{campanie}")
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(CampanieTutoriate, campanie) is None
    for model in (PozitieTutoriat, FormularIntrebare, AplicatieTutoriat):
        assert db.query(model).filter(model.id_campanie == campanie).count() == 0
    assert client.get(f"{URL}/campanie/{campanie}").status_code == 404
    assert client.get(f"{URL}/campanii").json()["campanii"] == []


def test_campania_goala_nu_pierde_date(client, campanie):
    b = client.get(f"{URL}/campanie/{campanie}/stergere").json()
    assert b["pierde_date"] is False


def test_nu_se_sterge_cat_ruleaza_planificarea(client, db, campanie):
    db.add(TutoriatPlanificare(id_campanie=campanie, stare="ruleaza", creat_la=datetime.now()))
    db.commit()
    assert client.delete(f"{URL}/campanie/{campanie}").status_code == 409
    assert client.delete(f"{URL}/campanie/999999").status_code == 404
