"""Instanța din bază: prietenii găsiți după email, nevoia de laborator, orele de practică și
sălile libere (din orarul semestrului), plus rezultatul rulării cu tutoriatele propuse."""
from __future__ import annotations

from datetime import time

from app.db.models import CampanieTutoriate, Ora, Perioada, Sala
from app.tutoriate.date import incarca_instanta
from app.tutoriate.planificare import Sali
from app.tutoriate.sali import sali_libere

from .conftest import AN, URL, ca
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401


def test_prietenii_laboratorul_si_orele_ajung_in_instanta(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, _ = recrutare["pozitii"]
    ids = []
    for sub, email, prieteni, sala in (("ana", "ana@s.unibuc.ro", ["bogdan@s.unibuc.ro"], "laborator"),
                                       ("bogdan", "bogdan@s.unibuc.ro", [], "seminar")):
        u = _student(client, db, fa_cookie, orar, sub=sub)
        a = client.post(APLICA, json=_corp(recrutare, materii=[{"id_pozitie": p1, "tip_sala": sala}],
                                           email_contact=email, prieteni=prieteni, ore_practica=60))
        assert a.status_code == 200, a.text
        ids.append((a.json()["id"], u.id))
    ca(client, fa_cookie(True, sub="admin"))
    for aid, _ in ids:
        client.put(f"{URL}/aplicatii/{aid}", json={"stare": "acceptat"})
    (_, ana), (_, bogdan) = ids
    inst = incarca_instanta(db, db.get(CampanieTutoriate, recrutare["campanie"]))
    assert inst.tutori[ana].prieteni == frozenset({bogdan}) and inst.tutori[bogdan].prieteni == frozenset()
    assert inst.tutori[ana].ore_practica == 60
    poz = next(p for p in inst.pozitii if p.id == p1)
    assert poz.laborator == frozenset({ana}) and set(poz.tutori) == {ana, bogdan}
    assert inst.max_tutori == 3


def test_salile_libere_pe_ora(db, orar, campanie):
    db.add_all([Sala(nume="S.101", slug="s-101", tip="fizica"), Sala(nume="L.301", slug="l-301", tip="fizica"),
                Sala(nume="Amf.1", slug="amf-1", tip="fizica"), Sala(nume="S.9", slug="s-9", tip="fizica", blocata=True)])
    db.flush()
    lab = db.query(Sala).filter_by(nume="L.301").one()
    p = db.query(Perioada).filter_by(an_univ=AN, semestru=1).one()
    # o oră doar în săptămânile impare tot ocupă laboratorul: tutoriatul e săptămânal
    db.add(Ora(id_grupa=orar.grupe["Grupa 231"].id_grupa, id_perioada=p.id_perioada, zi_saptamana="Luni",
               ora_inceput=time(9), ora_sfarsit=time(11), id_sala=lab.id_sala, frecventa="SI"))
    db.commit()
    sali = sali_libere(db, p, db.get(CampanieTutoriate, campanie))
    assert sali[("Marti", 8)] == Sali(1, 1)  # amfiteatrul și sala blocată nu contează
    # pe ore (#46): 9–11 ocupă orele 9 și 10; 8–9 și 11–12 rămân libere
    assert sali[("Luni", 8)] == Sali(1, 1) and sali[("Luni", 11)] == Sali(1, 1)
    assert sali[("Luni", 9)] == Sali(1, 0) and sali[("Luni", 10)] == Sali(1, 0)
    assert sali[("Luni", 20)] == Sali(1, 1)
