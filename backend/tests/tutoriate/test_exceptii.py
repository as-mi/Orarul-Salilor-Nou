"""#36: anularea sau mutarea unei ședințe; se vede public, în orar și în ICS."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from app.db.models import Sala
from app.public.export import evenimente
from app.tutoriate.exceptii_orar import anulat_in_saptamana
from app.tutoriate.publice import descrie_tutoriat

from .test_mele import _tutor
from .test_publice import _tut

ZILE_T = ("Luni", "Marti", "Miercuri", "Joi", "Vineri", "Sambata", "Duminica")


def _viitoare(zile: int = 7) -> date:
    return date.today() + timedelta(days=zile)


def _pregatit(client, db, fa_cookie, zi: date):  # noqa: ANN001
    t = _tut(db, zi_saptamana=ZILE_T[zi.weekday()])
    _tutor(client, db, fa_cookie, "ana", t)
    return t


def test_tutorul_anuleaza_o_sedinta_viitoare(client, db, orar, fa_cookie):
    zi = _viitoare()
    t = _pregatit(client, db, fa_cookie, zi)
    r = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "parțial"})
    assert r.status_code == 200, r.text
    # aceeași zi încă o dată: 409
    r2 = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "x"})
    assert r2.status_code == 409
    mele = client.get("/api/tutoriate/mele").json()["tutoriate"][0]
    assert [e["fel"] for e in mele["toate_exceptiile"]] == ["anulat"]
    assert client.delete(f"/api/tutoriate/{t.id_tutoriat}/exceptii/{r.json()['id']}").json() == {"ok": True}


def test_anularea_unei_sedinte_trecute_e_refuzata(client, db, orar, fa_cookie):
    zi = date.today() - timedelta(days=7)
    t = _pregatit(client, db, fa_cookie, zi)
    r = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "x"})
    assert r.status_code == 422 and "trecut" in r.json()["detail"]


def test_data_trebuie_sa_fie_ziua_tutoriatului(client, db, orar, fa_cookie):
    zi = _viitoare()
    t = _pregatit(client, db, fa_cookie, zi)
    r = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii",
                    json={"data": (zi + timedelta(days=1)).isoformat(), "fel": "anulat", "motiv": "x"})
    assert r.status_code == 422


def test_mutarea_cere_data_si_orele_noi(client, db, orar, fa_cookie):
    zi = _viitoare()
    t = _pregatit(client, db, fa_cookie, zi)
    url = f"/api/tutoriate/{t.id_tutoriat}/exceptii"
    corp = {"data": zi.isoformat(), "fel": "mutat", "motiv": "sala ocupată"}
    assert client.post(url, json=corp).status_code == 422
    assert client.post(url, json={**corp, "data_noua": zi.isoformat(), "inceput_nou": "18:00", "sfarsit_nou": "16:00"}).status_code == 422
    sala = Sala(nume="S.211", slug="s-211")
    db.add(sala)
    db.commit()
    r = client.post(url, json={**corp, "data_noua": (zi + timedelta(days=1)).isoformat(), "inceput_nou": "16:00",
                               "sfarsit_nou": "18:00", "sala_slug": "s-211"})
    assert r.status_code == 200 and r.json()["sala_noua"] == "S.211"


def test_altcineva_nu_poate_anula(client, db, orar, fa_cookie):
    zi = _viitoare()
    t = _tut(db, zi_saptamana=ZILE_T[zi.weekday()])
    _tutor(client, db, fa_cookie, "strain")
    r = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "x"})
    assert r.status_code == 403


def test_pagina_publica_arata_exceptia_saptamanii(client, db, orar, fa_cookie):
    zi = date.today() + timedelta(days=7 - date.today().weekday())  # lunea viitoare
    t = _pregatit(client, db, fa_cookie, zi)
    client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "x"})
    assert [e.fel for e in descrie_tutoriat(db, t, azi=zi).exceptii] == ["anulat"]


# ── ICS ───────────────────────────────────────────────────────────────────────────────


def _activitate(exceptii):  # noqa: ANN001
    return {"materie": "ProgAlgo", "tip": "tutoriat", "zi": "Marti", "inceput": "14:00", "sfarsit": "16:00",
            "sala": "S.101", "pentru": "Tutoriat INFO seria 13", "pentru_tip": "tutoriat", "exceptii": exceptii}


def test_ics_sedinta_anulata_lipseste_iar_cea_mutata_apare_la_noua_ora():
    marti = [date(2026, 10, 6), date(2026, 10, 13), date(2026, 10, 20)]
    zile = [(z, None) for z in marti]
    exceptii = [
        {"data": "2026-10-06", "fel": "anulat", "data_noua": None, "inceput_nou": None, "sfarsit_nou": None, "sala_noua": None, "motiv": "x"},
        {"data": "2026-10-13", "fel": "mutat", "data_noua": "2026-10-15", "inceput_nou": "16:00", "sfarsit_nou": "18:00",
         "sala_noua": "S.211", "motiv": "y"},
    ]
    ev = evenimente([_activitate(exceptii)], zile, "meu", "https://x", "orar")
    assert [(e.inceput, e.sfarsit, e.loc) for e in ev] == [
        (datetime(2026, 10, 15, 16), datetime(2026, 10, 15, 18), "S.211"),
        (datetime(2026, 10, 20, 14), datetime(2026, 10, 20, 16), "S.101"),
    ]
    # fără excepții: toate trei
    assert len(evenimente([_activitate([])], zile, "meu", "https://x", "orar")) == 3


def test_anulat_in_saptamana():
    luni = date(2026, 10, 12)
    assert anulat_in_saptamana([{"data": "2026-10-13", "fel": "anulat"}], luni)
    assert not anulat_in_saptamana([{"data": "2026-10-13", "fel": "mutat", "data_noua": "2026-10-15"}], luni)
    assert anulat_in_saptamana([{"data": "2026-10-13", "fel": "mutat", "data_noua": "2026-10-20"}], luni)
    assert not anulat_in_saptamana([{"data": "2026-10-20", "fel": "anulat"}], luni)


def test_mutata_in_saptamana_curenta_din_alta_saptamana():
    from app.tutoriate.exceptii_orar import exceptie_in_saptamana

    luni = date(2026, 10, 12)
    ex = [{"data": "2026-10-20", "fel": "mutat", "data_noua": "2026-10-15"}]
    assert exceptie_in_saptamana(ex, luni) == "mutat"
    assert exceptie_in_saptamana(ex, date(2026, 10, 5)) is None


def test_ics_toata_ziua_arata_ora_si_sala_noi():
    zile = [(date(2026, 10, 13), None)]
    ex = [{"data": "2026-10-13", "fel": "mutat", "data_noua": "2026-10-15", "inceput_nou": "16:00", "sfarsit_nou": "18:00",
           "sala_noua": "S.211", "motiv": "y"}]
    ev = evenimente([_activitate(ex)], zile, "meu", "https://x", "orar", toata_ziua=True)
    assert ev[0].titlu.startswith("16:00–18:00") and ev[0].titlu.endswith("· S.211")


def test_motivul_din_spatii_e_refuzat(client, db, orar, fa_cookie):
    zi = _viitoare()
    t = _pregatit(client, db, fa_cookie, zi)
    r = client.post(f"/api/tutoriate/{t.id_tutoriat}/exceptii", json={"data": zi.isoformat(), "fel": "anulat", "motiv": "   "})
    assert r.status_code == 422
