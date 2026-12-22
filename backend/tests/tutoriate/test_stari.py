"""#20: mașina de stări a campaniei, ca funcție pură și prin API."""
from __future__ import annotations

from datetime import datetime, time

import pytest

from app.db.models import CampanieTutoriate, Materie, PozitieTutoriat, Tutoriat
from app.domain.tutoriate import (
    STARI, TRANZITII, ContextCampanie, TranzitieRefuzata, accepta_aplicatii, tranzitie, tranzitii_posibile,
)

GATA = dict(nr_pozitii=1, planificare_publicata=True, alta_activa=False)


@pytest.mark.parametrize("din,in_", [(d, i) for d in STARI for i in TRANZITII[d]])
def test_tranzitiile_permise_trec_cand_conditiile_sunt_indeplinite(din, in_):
    assert tranzitie(ContextCampanie(stare=din, **GATA), in_) == in_


@pytest.mark.parametrize("din,in_", [(d, i) for d in STARI for i in STARI if i not in TRANZITII[d]])
def test_tranzitiile_nepermise_sunt_refuzate(din, in_):
    with pytest.raises(TranzitieRefuzata):
        tranzitie(ContextCampanie(stare=din, **GATA), in_)


def test_recrutarea_cere_o_pozitie():
    with pytest.raises(TranzitieRefuzata, match="cel puțin o poziție"):
        tranzitie(ContextCampanie(stare="draft"), "recrutare_deschisa")


def test_activ_cere_planificarea_publicata():
    with pytest.raises(TranzitieRefuzata, match="publicarea planificării"):
        tranzitie(ContextCampanie(stare="selectie_si_planificare", nr_pozitii=1), "activ")


def test_o_singura_campanie_activa_pe_semestru():
    c = ContextCampanie(stare="selectie_si_planificare", nr_pozitii=1, planificare_publicata=True, alta_activa=True)
    with pytest.raises(TranzitieRefuzata, match="deja activă"):
        tranzitie(c, "activ")


def test_sesiunea_incheiata_e_finala():
    assert tranzitii_posibile(ContextCampanie(stare="sesiune_incheiata", **GATA)) == []


def test_doar_recrutarea_deschisa_accepta_aplicatii():
    assert [s for s in STARI if accepta_aplicatii(s)] == ["recrutare_deschisa"]


# ---------------------------------------------------------------- prin API

URL = "/api/admin/tutoriate"


def _campanie(client, **v) -> int:
    r = client.post(f"{URL}/campanii", json={"an_univ": "2026-2027", "semestru": 1, **v})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _pozitie(db, id_campanie):
    m = Materie(nume="ProgAlgo", slug=f"progalgo-{id_campanie}")
    db.add(m)
    db.flush()
    db.add(PozitieTutoriat(id_campanie=id_campanie, id_materie=m.id_materie, specializare="INFO", an_studiu=1, serii="13"))
    db.commit()


def test_campania_noua_e_ciorna_si_spune_ce_lipseste(client):
    cid = _campanie(client)
    d = client.get(f"{URL}/campanie/{cid}").json()
    assert d["campanie"]["stare"] == "draft"
    assert d["tranzitii"] == []
    assert d["pasi"][0] == {"text": "Adaugă cel puțin o poziție", "facut": False}


def test_tranzitia_refuzata_e_422_cu_motivul(client):
    cid = _campanie(client)
    r = client.post(f"{URL}/campanie/{cid}/stare", json={"stare": "recrutare_deschisa"})
    assert r.status_code == 422
    assert r.json()["detail"] == "recrutarea cere cel puțin o poziție deschisă"


def test_drumul_complet_pana_la_sesiune(client, db):
    cid = _campanie(client)
    _pozitie(db, cid)
    for stare in ("recrutare_deschisa", "selectie_si_planificare"):
        r = client.post(f"{URL}/campanie/{cid}/stare", json={"stare": stare})
        assert r.status_code == 200, r.text
    assert client.post(f"{URL}/campanie/{cid}/stare", json={"stare": "activ"}).status_code == 422
    db.add(Tutoriat(an_univ="2026-2027", semestru=1, materie="ProgAlgo", zi_saptamana="Luni", ora_inceput=time(8),
                    ora_sfarsit=time(10), specializare="INFO", serii="13", creat_la=datetime.now(), id_campanie=cid))
    db.commit()
    assert client.post(f"{URL}/campanie/{cid}/stare", json={"stare": "activ"}).json()["campanie"]["stare"] == "activ"
    r = client.post(f"{URL}/campanie/{cid}/stare", json={"stare": "sesiune_incheiata"}).json()
    assert (r["campanie"]["stare"], r["tranzitii"]) == ("sesiune_incheiata", [])


def test_a_doua_campanie_deschisa_pe_semestru_e_refuzata(client, db):
    _campanie(client)
    r = client.post(f"{URL}/campanii", json={"an_univ": "2026-2027", "semestru": 1})
    assert r.status_code == 409
    # după sesiune, semestrul poate primi o campanie nouă
    db.query(CampanieTutoriate).update({"stare": "sesiune_incheiata"})
    db.commit()
    _campanie(client)


def test_campania_nu_mai_are_praguri(client):
    cid = _campanie(client)
    assert "praguri" not in client.get(f"{URL}/campanie/{cid}").json()["campanie"]
    assert client.put(f"{URL}/campanie/{cid}", json={"praguri": {"unu": 75, "doi": 85, "trei": 95}}).status_code == 405
