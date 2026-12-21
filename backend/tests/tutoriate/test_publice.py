"""#33: pagina publică a tutoriatelor active."""
from __future__ import annotations

from datetime import date, datetime, time

from app.db.models import CampanieTutoriate, Tutor, Tutoriat, TutoriatAnunt, TutoriatExceptie, User

from .conftest import AN, ca

PUBLIC = "/api/tutoriate/campanie"


def _tut(db, **v) -> Tutoriat:
    t = Tutoriat(**{"an_univ": AN, "semestru": 1, "materie": "ProgAlgo", "zi_saptamana": "Marti", "ora_inceput": time(14),
                    "ora_sfarsit": time(16), "specializare": "INFO", "serii": "13,14", "creat_la": datetime.now(), **v})
    db.add(t)
    db.commit()
    return t


def test_fara_campanie_se_vad_tutoriatele_din_ocr(client, db, orar):
    _tut(db, materie="Din OCR")
    r = client.get(PUBLIC).json()
    assert (r["sursa"], [t["materie"] for t in r["tutoriate"]]) == ("ocr", ["Din OCR"])
    assert r["tutoriate"][0]["cheie"] == "Din OCR|tutoriat|Marti|14:00|16:00|"


def test_nimic_fara_tutoriate(client, orar):
    assert client.get(PUBLIC).json()["sursa"] == "nimic"


def test_campania_activa_isi_arata_tutoriatele_cu_tutori_anunt_si_exceptii(client, db, orar, fa_cookie):
    c = CampanieTutoriate(an_univ=AN, semestru=1, stare="activ", creat_de="x", creat_la=datetime.now())
    db.add(c)
    db.commit()
    _tut(db, materie="Din OCR")
    t = _tut(db, id_campanie=c.id_campanie, link_whatsapp="https://chat.whatsapp.com/abc", link_github="https://github.com/a/b")
    u = User(nume="Ana Tutore", sso_sub="ana")
    db.add(u)
    db.flush()
    db.add(Tutor(id_user=u.id, id_tutoriat=t.id_tutoriat))
    db.add(TutoriatAnunt(id_tutoriat=t.id_tutoriat, text="Recursivitate", id_autor=u.id, creat_la=datetime.now()))
    db.add(TutoriatExceptie(id_tutoriat=t.id_tutoriat, data=date.today(), fel="anulat", motiv="parțial", creat_la=datetime.now()))
    db.commit()
    r = client.get(PUBLIC).json()
    assert r["sursa"] == "campanie" and len(r["tutoriate"]) == 1
    x = r["tutoriate"][0]
    assert x["tutori"] == ["Ana Tutore"] and x["ultimul_anunt"]["text"] == "Recursivitate"
    assert [e["fel"] for e in x["exceptii"]] == ["anulat"]
    assert x["link_whatsapp"].startswith("https://chat.whatsapp.com/")


def test_seria_mea_pentru_filtrul_doar_ale_mele(client, db, orar, fa_cookie):
    ca(client, fa_cookie(False, sub="stud"))
    client.get("/api/me")
    u = db.query(User).filter_by(sso_sub="stud").one()
    u.id_grupa = orar.grupe["Grupa 132"].id_grupa
    db.commit()
    assert client.get(PUBLIC).json()["serie_mea"] == {"specializare": "INFO", "an_studiu": 1, "serie": "13"}


def test_sesiunea_incheiata_se_vede_pana_la_o_campanie_noua(client, db, orar):
    c = CampanieTutoriate(an_univ=AN, semestru=1, stare="sesiune_incheiata", creat_de="x", creat_la=datetime.now())
    db.add(c)
    db.commit()
    _tut(db, id_campanie=c.id_campanie)
    _tut(db, id_campanie=c.id_campanie, materie="Analiza", link_github="https://github.com/a/b")
    r = client.get(PUBLIC).json()
    assert r["campanie"]["stare"] == "sesiune_incheiata" and len(r["tutoriate"]) == 2
    db.add(CampanieTutoriate(an_univ=AN, semestru=1, stare="draft", creat_de="x", creat_la=datetime.now()))
    db.commit()
    assert client.get(PUBLIC).json()["campanie"] is None
