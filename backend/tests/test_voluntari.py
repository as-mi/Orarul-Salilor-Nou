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
