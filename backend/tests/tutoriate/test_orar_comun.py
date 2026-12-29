"""Tutoriatele citesc orarul din același loc și în același mod ca aplicația: orarul grupei ca
`/api/orar/grupa/{slug}`, al contului ca „Orarul meu” (`/api/eu/orar`)."""
from __future__ import annotations

from app.domain.personalizare import cheie
from app.tutoriate.date import incarca_instanta
from app.db.models import CampanieTutoriate

from .test_aplicare import APLICA, _student, recrutare  # noqa: F401


def _cheie(client, slug: str, materie: str) -> str:
    orar = client.get(f"/api/orar/grupa/{slug}").json()
    return cheie(next(a for a in orar["activitati"] if a["materie"] == materie))


def test_orele_scoase_din_orarul_meu_nu_sunt_ocupate(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar)
    assert client.get(APLICA).json()["ocupate"] == [{"zi": "Joi", "slot": h, "stare": "nu_pot"} for h in (14, 15)]
    bd = _cheie(client, "grupa-231", "BD")
    assert client.put("/api/eu/orar/ascunse", json={"ascunse": [bd], "tutoriate_alese": []}).status_code == 200
    assert client.get(APLICA).json()["ocupate"] == []


def test_orele_adaugate_in_orarul_meu_sunt_ocupate(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    _student(client, db, fa_cookie, orar)
    algebra = _cheie(client, "grupa-101", "Algebra")
    assert client.post("/api/eu/orar/adaugate", json={"slug": "grupa-101", "cheie": algebra}).status_code == 200
    ocupate = {(x["zi"], x["slot"]) for x in client.get(APLICA).json()["ocupate"]}
    assert ocupate == {("Joi", 14), ("Joi", 15), ("Vineri", 8), ("Vineri", 9)}


def test_planificarea_vede_orarul_grupelor_ca_pagina_lor(client, db, orar, recrutare):  # noqa: F811
    c = db.get(CampanieTutoriate, recrutare["campanie"])
    inst = incarca_instanta(db, c)
    progalgo = next(p for p in inst.pozitii if p.materie == "ProgAlgo")
    # Seria 13 are ProgAlgo luni 8–10 și Analiza miercuri 12–14 (cursurile seriei); Grupa 141, ProgAlgo marți 10–12
    ocupat = {g.nume: g.ocupat for g in progalgo.grupe}
    assert ("Luni", 8) in ocupat["Grupa 131"] and ("Miercuri", 12) in ocupat["Grupa 132"]
    # tutoriatele încep la orice oră (#46): 10–12 se suprapune cu 9–11, 10–12 și 11–13
    assert ocupat["Grupa 141"] == frozenset({("Marti", 9), ("Marti", 10), ("Marti", 11)})
