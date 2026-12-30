"""#45: termenul-limită al aplicațiilor, numărătoarea inversă și închiderea formularului."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.db.models import CampanieTutoriate
from app.domain.tutoriate import accepta_aplicatii, in_utc, termen_depasit

from .conftest import URL
from .test_aplicare import APLICA, _corp, _student, recrutare  # noqa: F401
from .test_publice import PUBLIC

ACUM = datetime(2027, 1, 10, 12, 0)


def test_termenul_inchide_recrutarea_la_momentul_lui():
    assert not termen_depasit(None, ACUM)
    assert not termen_depasit(ACUM + timedelta(minutes=1), ACUM)
    assert termen_depasit(ACUM, ACUM)
    assert accepta_aplicatii("recrutare_deschisa", None, ACUM)
    assert accepta_aplicatii("recrutare_deschisa", ACUM + timedelta(hours=1), ACUM)
    assert not accepta_aplicatii("recrutare_deschisa", ACUM - timedelta(hours=1), ACUM)
    assert not accepta_aplicatii("draft", ACUM + timedelta(hours=1), ACUM)


def test_momentul_cu_fus_se_pastreaza_in_utc():
    bucuresti = timezone(timedelta(hours=2))
    assert in_utc(datetime(2027, 1, 10, 23, 59, tzinfo=bucuresti)) == datetime(2027, 1, 10, 21, 59)
    assert in_utc(ACUM) == ACUM


def _viitor(zile: int = 7) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=zile)).isoformat()


def test_termenul_se_stabileste_la_ciorna_si_doar_in_viitor(client, campanie):
    url = f"{URL}/campanie/{campanie}/termen"
    assert client.put(url, json={"termen": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()}).status_code == 422
    d = client.put(url, json={"termen": _viitor()}).json()
    assert d["campanie"]["termen_aplicare"].endswith(("Z", "+00:00"))
    assert next(p for p in d["pasi"] if "termenul" in p["text"])["facut"] is True
    # se poate și șterge
    assert client.put(url, json={"termen": None}).json()["campanie"]["termen_aplicare"] is None


def test_dupa_termen_formularul_nu_mai_primeste_aplicatii(client, db, fa_cookie, orar, recrutare):  # noqa: F811
    cid = recrutare["campanie"]
    client.put(f"{URL}/campanie/{cid}/termen", json={"termen": _viitor(3)})
    # cât e deschis: pagina publică are termenul, pentru numărătoarea inversă
    pub = client.get(PUBLIC).json()
    assert pub["recrutare_deschisa"] is True and pub["termen_aplicare"] is not None

    c = db.get(CampanieTutoriate, cid)
    c.termen_aplicare = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db.commit()
    pub = client.get(PUBLIC).json()
    assert (pub["recrutare_deschisa"], pub["termen_aplicare"]) == (False, None)
    _student(client, db, fa_cookie, orar)
    f = client.get(APLICA).json()
    assert (f["deschis"], f["motiv"]) == (False, "Termenul-limită al aplicațiilor a trecut.")
    r = client.post(APLICA, json=_corp(recrutare))
    assert r.status_code == 422 and "Termenul-limită" in r.text


def test_termenul_nu_se_mai_muta_dupa_recrutare(client, recrutare):  # noqa: F811
    cid = recrutare["campanie"]
    assert client.post(f"{URL}/campanie/{cid}/stare", json={"stare": "selectie_si_planificare"}).status_code == 200
    assert client.put(f"{URL}/campanie/{cid}/termen", json={"termen": _viitor()}).status_code == 422
