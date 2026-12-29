"""#28: evaluarea aplicațiilor, derogările și alocarea pe poziții."""
from __future__ import annotations

import pytest

from app.domain.tutoriate import (
    STARI_APLICATIE, TRANZITII_APLICATIE, TranzitieRefuzata, acceptat_la_materie, poate_fi_alocat,
    stare_la_materie, tranzitie_aplicatie, verifica_pozitii_acoperite,
)

from app.db.models import AplicatieMaterie, AplicatieTutoriat, User
from app.tutoriate.date import candidati

from .conftest import URL, ca
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401


@pytest.mark.parametrize("din,in_", [(d, i) for d in STARI_APLICATIE for i in TRANZITII_APLICATIE[d]])
def test_tranzitiile_aplicatiei(din, in_):
    assert tranzitie_aplicatie(din, in_) == in_


def test_stare_necunoscuta_e_refuzata():
    with pytest.raises(TranzitieRefuzata):
        tranzitie_aplicatie("acceptat", "castigat")


def test_alocarea_cere_eligibilitate_fortare_sau_derogare_aprobata():
    assert poate_fi_alocat(True, False, None)
    assert poate_fi_alocat(False, True, None)
    assert poate_fi_alocat(False, False, "aprobata")
    assert not poate_fi_alocat(False, False, "ceruta")
    assert not poate_fi_alocat(False, False, "respinsa")


def test_decizia_pe_materie_urmeaza_aplicatia_daca_lipseste():
    # #50: o materie respinsă scoate tutorul doar de acolo; fără decizie, contează aplicația
    assert acceptat_la_materie("acceptat", None) and acceptat_la_materie("acceptat", "acceptat")
    assert not acceptat_la_materie("acceptat", "respins")
    assert not acceptat_la_materie("in_asteptare", "acceptat")
    assert stare_la_materie("acceptat", "respins") == "respins"
    assert stare_la_materie("acceptat", None) == "acceptat"
    assert stare_la_materie("respins", "acceptat") == "respins"


def test_planificarea_cere_tutor_pe_fiecare_pozitie_sau_confirmare():
    with pytest.raises(TranzitieRefuzata, match="ProgAlgo"):
        verifica_pozitii_acoperite(["ProgAlgo"], confirmat=False)
    verifica_pozitii_acoperite(["ProgAlgo"], confirmat=True)
    verifica_pozitii_acoperite([], confirmat=False)


def _aplicatie(client, db, fa_cookie, orar, r, grupa, materii):
    """O aplicație trimisă din Grupa 231 (eligibilă). Pentru altă grupă, contul trece după
    trimitere în ea și materiile devin neeligibile, ca o aplicație veche cu derogare cerută."""
    _student(client, db, fa_cookie, orar, grupa="Grupa 231", sub=grupa)
    corp = _corp(r, materii=[{k: v for k, v in m.items() if k != "justificare_derogare"} for m in materii])
    a = client.post(APLICA, json=corp)
    assert a.status_code == 200, a.text
    if grupa != "Grupa 231":
        u = db.query(User).filter_by(sso_sub=grupa).one()
        u.id_grupa = orar.grupe[grupa].id_grupa
        ap = db.get(AplicatieTutoriat, a.json()["id"])
        ap.eligibil, ap.derogare_ceruta = False, True
        for m in db.query(AplicatieMaterie).filter_by(id_aplicatie=ap.id_aplicatie):
            m.eligibil, m.stare_derogare, m.justificare = False, "ceruta", "Am 10."
        db.commit()
    ca(client, fa_cookie(True, sub="admin"))
    return a.json()["id"]


def test_acceptare_alocare_si_contorul_pozitiei(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, _ = recrutare["pozitii"]
    aid = _aplicatie(client, db, fa_cookie, orar, recrutare, "Grupa 231", [{"id_pozitie": p1}])
    assert client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p1]}).status_code == 422  # neacceptat
    a = client.put(f"{URL}/aplicatii/{aid}", json={"stare": "acceptat", "nota": "foarte bun"}).json()
    assert (a["stare"], a["nota"]) == ("acceptat", "foarte bun")
    a = client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p1]}).json()
    assert a["materii"][0]["alocat"] is True
    pozitie = next(p for p in client.get(f"{URL}/campanie/{recrutare['campanie']}/pozitii").json()["pozitii"] if p["id"] == p1)
    assert pozitie["nr_tutori"] == 1
    # respins → alocarea dispare
    a = client.put(f"{URL}/aplicatii/{aid}", json={"stare": "respins"}).json()
    assert a["materii"][0]["alocat"] is False


def test_alocarea_pe_o_pozitie_neeligibila_cere_derogare_aprobata(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, _ = recrutare["pozitii"]
    aid = _aplicatie(client, db, fa_cookie, orar, recrutare, "Grupa 101", [{"id_pozitie": p1, "justificare_derogare": "Am 10."}])
    client.put(f"{URL}/aplicatii/{aid}", json={"stare": "acceptat"})
    assert client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p1]}).status_code == 422
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"stare": "aprobata"}).json()
    assert a["materii"][0]["stare_derogare"] == "aprobata"
    assert client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p1]}).status_code == 200
    # respingerea derogării scoate alocarea
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"stare": "respinsa"}).json()
    assert a["materii"][0]["alocat"] is False


def test_eligibilitatea_fortata_cere_nota(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, _ = recrutare["pozitii"]
    aid = _aplicatie(client, db, fa_cookie, orar, recrutare, "Grupa 101", [{"id_pozitie": p1, "justificare_derogare": "x"}])
    assert client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"fortat": True}).status_code == 422
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"fortat": True, "nota": "A predat la cerc."}).json()
    assert a["materii"][0]["fortat"] is True and a["eligibil"] is True and "cerc" in a["nota"]


def test_derogare_pe_materie_eligibila_e_refuzata(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, _ = recrutare["pozitii"]
    aid = _aplicatie(client, db, fa_cookie, orar, recrutare, "Grupa 231", [{"id_pozitie": p1}])
    assert client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"stare": "aprobata"}).status_code == 422


def test_acceptare_si_respingere_pe_fiecare_materie(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    p1, p2 = recrutare["pozitii"]
    aid = _aplicatie(client, db, fa_cookie, orar, recrutare, "Grupa 231", [{"id_pozitie": p1}, {"id_pozitie": p2}])
    # acceptat la o materie = aplicația acceptată (#50)
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"decizie": "acceptat"}).json()
    assert a["stare"] == "acceptat"
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p2}", json={"decizie": "respins"}).json()
    # planificarea îl ia în calcul doar la materia acceptată
    cand, *_ = candidati(db, recrutare["campanie"])
    assert (len(cand[p1]), len(cand[p2])) == (1, 0)
    stari = {m["id_pozitie"]: (m["decizie"], m["stare"]) for m in a["materii"]}
    assert stari == {p1: ("acceptat", "acceptat"), p2: ("respins", "respins")}
    # pe materia respinsă nu se alocă și nu e numărat la poziție
    assert client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p2]}).status_code == 422
    pozitii = {p["id"]: p for p in client.get(f"{URL}/campanie/{recrutare['campanie']}/pozitii").json()["pozitii"]}
    assert (pozitii[p1]["nr_tutori"], pozitii[p2]["nr_tutori"]) == (1, 0)
    # alocat, apoi respins la materie → alocarea dispare
    client.put(f"{URL}/aplicatii/{aid}/alocare", json={"id_pozitii": [p1]})
    a = client.put(f"{URL}/aplicatii/{aid}/materii/{p1}", json={"decizie": "respins"}).json()
    assert all(not m["alocat"] for m in a["materii"])
