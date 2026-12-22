"""Importul în Calendarul ASMI din CSV și ICS."""
from __future__ import annotations

from datetime import datetime

import pytest

from app.auth import COOKIE_NAME
from app.db.vocabular import CATEGORII_EVENIMENT
from app.domain.import_calendar import MODEL_CSV, EroareFisier, citeste

URL = "/api/admin/calendar/import"


def _csv(*randuri: str, cap: str = "titlu,data,ora_inceput,data_sfarsit,ora_sfarsit,categorie,loc,link,descriere") -> bytes:
    return ("\n".join([cap, *randuri]) + "\n").encode()


# ---------------------------------------------------------------- citirea (fără bază)


def test_modelul_se_citeste_fara_erori():
    r = citeste("model.csv", MODEL_CSV.encode("utf-8-sig"), CATEGORII_EVENIMENT)
    assert r.erori == [] and len(r.randuri) == 6
    atelier, inscrieri, termen, online, iesire, ziua = r.randuri
    assert (ziua.culoare, ziua.repeta_anual) == ("#f472b6", True)
    assert (atelier.culoare, atelier.repeta_anual) == (None, False)
    assert (atelier.inceput, atelier.sfarsit) == (datetime(2027, 3, 10, 18), datetime(2027, 3, 10, 20))
    assert inscrieri.toata_ziua and inscrieri.sfarsit == datetime(2027, 3, 15, 23, 59)
    assert termen.fara_sfarsit and termen.categorie == "termen"
    assert online.inceput == datetime(2027, 4, 11, 19, 30)
    assert (atelier.public, online.public, iesire.public) == ("", "voluntari:design-pr;educational", "voluntari")


def test_csv_cu_punct_si_virgula_si_categorie_dupa_eticheta():
    text = "Titlu;Data;Ora început;Categorie\n„Bal”;24.12.2027;20:00;Înscriere\n".encode()
    r = citeste("x.csv", text, CATEGORII_EVENIMENT)
    assert r.erori == [] and r.randuri[0].categorie == "inscriere" and r.randuri[0].fara_sfarsit


def test_exportul_google_calendar():
    text = _csv(
        "Seminar,03/15/2027,10:00 AM,03/15/2027,12:00 PM",
        "Seminar,15/03/2027,10:00 AM,15/03/2027,12:00 PM",
        cap="Subject,Start Date,Start Time,End Date,End Time",
    )
    r = citeste("google.csv", text, CATEGORII_EVENIMENT)
    assert [n for n, _ in r.erori] == [2]  # luna 15 nu există: data e citită zi/lună
    assert r.randuri[0].inceput == datetime(2027, 3, 15, 10) and r.randuri[0].sfarsit == datetime(2027, 3, 15, 12)


def test_randurile_gresite_au_numarul_lor():
    r = citeste("x.csv", _csv(",2027-01-01", "Ok,mâine", "Ok,2027-01-01,25:00", "Ok,2027-01-01,,,,dans"), CATEGORII_EVENIMENT)
    assert [n for n, _ in r.erori] == [2, 3, 4, 5]
    assert "titlul" in r.erori[0][1] and "categoria" in r.erori[3][1]


def test_fara_coloana_titlu_tot_fisierul_e_refuzat():
    with pytest.raises(EroareFisier, match="titlu"):
        citeste("x.csv", b"nume_gresit,data\nA,2027-01-01\n", CATEGORII_EVENIMENT)


ICS = """BEGIN:VCALENDAR\r
VERSION:2.0\r
BEGIN:VEVENT\r
SUMMARY:Atelier\\, cu virgulă\r
DTSTART:20270310T160000Z\r
DTEND:20270310T180000Z\r
LOCATION:https://meet.google.com/abc\r
DESCRIPTION:Rândul unu\\nrândul doi foarte lung care continuă\r
  pe linia următoare\r
BEGIN:VALARM\r
DESCRIPTION:alarmă\r
END:VALARM\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Sesiune\r
DTSTART;VALUE=DATE:20270601\r
DTEND;VALUE=DATE:20270615\r
RRULE:FREQ=YEARLY\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Termen\r
DTSTART;TZID=Europe/Bucharest:20270401T235900\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Anulat\r
STATUS:CANCELLED\r
DTSTART:20270402T100000Z\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Fără dată\r
END:VEVENT\r
END:VCALENDAR\r
"""


def test_ics():
    r = citeste("cal.ics", ICS.encode(), CATEGORII_EVENIMENT)
    atelier, sesiune, termen = r.randuri
    assert atelier.titlu == "Atelier, cu virgulă"
    assert (atelier.inceput, atelier.sfarsit) == (datetime(2027, 3, 10, 18), datetime(2027, 3, 10, 20))  # UTC → ora României
    assert atelier.descriere == "Rândul unu\nrândul doi foarte lung care continuă pe linia următoare"
    assert sesiune.toata_ziua and sesiune.sfarsit == datetime(2027, 6, 14, 23, 59)  # DTEND exclusiv
    assert sesiune.repeta_anual and not sesiune.avertismente  # RRULE:FREQ=YEARLY = în fiecare an
    assert termen.fara_sfarsit and termen.inceput == datetime(2027, 4, 1, 23, 59)
    assert [n for n, _ in r.erori] == [5]  # „Anulat” e sărit fără eroare


# ---------------------------------------------------------------- API


def _trimite(client, continut: bytes, nume="cal.csv", aplica=False, alese=""):
    return client.post(URL, files={"fisier": (nume, continut)}, data={"aplica": "true" if aplica else "false", "alese": alese})


def test_modelul_se_descarca(client):
    r = client.get(f"{URL}/model")
    assert r.status_code == 200 and "model-calendar-asmi.csv" in r.headers["content-disposition"]
    assert r.content.startswith(b"\xef\xbb\xbftitlu,data")


def _departamente(db) -> None:
    from app.db.models import Departament

    db.add_all([
        Departament(cheie="design-pr", nume="Design & PR", culoare="#f472b6", ordine=0),
        Departament(cheie="educational", nume="Educațional", culoare="#4cc9f0", ordine=1),
        Departament(cheie="human-resources", nume="Human Resources", culoare="#6ee06a", ordine=2),
    ])
    db.commit()


def test_previzualizarea_nu_adauga_nimic_apoi_importul_adauga_o_singura_data(client, db):
    _departamente(db)
    r = _trimite(client, MODEL_CSV.encode())
    assert r.status_code == 200, r.text
    assert r.json()["noi"] == 6 and r.json()["adaugate"] == 0
    sedinta = next(e for e in r.json()["evenimente"] if e["titlu"] == "Ședință de departament")
    assert not sedinta["public"] and [p["valoare"] for p in sedinta["publicuri"]] == ["design-pr", "educational"]
    luna = client.get("/api/calendar?luna=2027-03").json()["evenimente"]
    assert not any(e["titlu"] == "Atelier Git pentru începători" for e in luna)

    r = _trimite(client, MODEL_CSV.encode(), aplica=True).json()
    assert r["adaugate"] == 6
    luna = client.get("/api/calendar?luna=2027-04").json()["evenimente"]
    online = next(e for e in luna if e["titlu"] == "Ședință de departament")
    assert online["tip_loc"] == "online" and not online["public"] and online["categorie"] == "sedinta"
    assert {(p["tip"], p["valoare"]) for p in online["publicuri"]} == {("dep", "design-pr"), ("dep", "educational")}
    inscrieri = next(e for e in client.get("/api/calendar?luna=2027-03").json()["evenimente"] if e["titlu"] == "Înscrieri voluntari")
    assert [(p["tip"], p["valoare"]) for p in inscrieri["publicuri"]] == [("conectati", "")]

    # a doua oară: totul există deja
    r = _trimite(client, MODEL_CSV.encode(), aplica=True).json()
    assert (r["adaugate"], r["existente"], r["noi"]) == (0, 6, 0)


def test_coloana_public(client, db):
    _departamente(db)
    cap = "titlu,data,public"
    r = _trimite(client, _csv(
        "A,2027-03-10,HR",                         # un departament direct, după inițiale
        'B,2027-03-10,"voluntari:Design & PR, educațional"',
        "C,2027-03-10,cddd|studenti",
        "D,2027-03-10,rol:membri",
        "E,2027-03-10,Marketing",                  # necunoscut
        "F,2027-03-10,Toată lumea",
        "G,2027-03-10,cddd|ani terminali",
        cap=cap,
    )).json()
    pub = {e["titlu"]: (e["public"], [(p["tip"], p["valoare"]) for p in e["publicuri"]]) for e in r["evenimente"]}
    assert pub == {
        "A": (False, [("dep", "human-resources")]),
        "B": (False, [("dep", "design-pr"), ("dep", "educational")]),
        "C": (False, [("rol", "cddd"), ("studenti", "")]),
        "D": (False, [("rol", "membri")]),
        "F": (True, []),
        "G": (False, [("rol", "cddd"), ("terminal", "")]),
    }
    assert [e["rand"] for e in r["erori"]] == [6] and "Marketing" in r["erori"][0]["mesaj"]


def test_se_importa_doar_randurile_alese(client, db):
    r = _trimite(client, _csv("A,2027-03-10,,,,,,,", "B,2027-03-11,,,,,,,", "C,2027-03-12,,,,,,,"), aplica=True, alese="3").json()
    assert r["adaugate"] == 1
    titluri = {e["titlu"] for e in client.get("/api/calendar?luna=2027-03").json()["evenimente"]}
    assert "B" in titluri and not titluri & {"A", "C"}


def test_erorile_de_validare_se_raporteaza_pe_rand(client):
    r = _trimite(
        client,
        _csv(
            "Bun,2027-05-05,10:00",
            f"{'x' * 200},2027-05-05,10:00",
            "Invers,2027-05-05,12:00,,10:00",
            "Link,2027-05-05,10:00,,11:00,,,javascript:alert(1)",
        ),
    ).json()
    assert r["noi"] == 1
    assert [e["rand"] for e in r["erori"]] == [3, 4, 5]
    assert "prea lung" in r["erori"][0]["mesaj"]


def test_fisier_gresit(client):
    assert _trimite(client, b"\x89PNG\r\n", nume="poza.png").status_code == 422
    assert _trimite(client, b"", nume="gol.csv").status_code == 422


def test_doar_cu_permisiunea_evenimente(client, cookie_student):
    client.cookies.set(COOKIE_NAME, cookie_student)
    assert _trimite(client, MODEL_CSV.encode()).status_code == 403
    assert client.get(f"{URL}/model").status_code == 403


def test_coloanele_culoare_si_repeta_anual(client):
    r = _trimite(client, _csv(
        "A,2027-03-10,#F472B6,da",
        "B,2027-03-11,4ade80,",
        "C,2027-03-12,#abc,nu",
        "D,2027-03-13,roșu,",
        "E,2027-03-14,,poate",
        cap="titlu,data,culoare,repeta_anual",
    )).json()
    ev = {e["titlu"]: (e["culoare"], e["repeta_anual"]) for e in r["evenimente"]}
    assert ev == {"A": ("#f472b6", True), "B": ("#4ade80", False), "C": ("#aabbcc", False)}
    assert [(e["rand"], "culoarea" in e["mesaj"] or "repeta_anual" in e["mesaj"]) for e in r["erori"]] == [(5, True), (6, True)]
    _trimite(client, _csv("A,2027-03-10,#f472b6,da", cap="titlu,data,culoare,repeta_anual"), aplica=True)
    a = [e for e in client.get("/api/calendar?luna=2028-03").json()["evenimente"] if e["titlu"] == "A"]
    assert len(a) == 1 and a[0]["culoare"] == "#f472b6" and a[0]["an_repetare"] == 2028


def test_ics_anual_devine_repetare_anuala():
    ics = (
        "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:Ziua ASMI\r\nDTSTART;VALUE=DATE:20270520\r\nRRULE:FREQ=YEARLY\r\nEND:VEVENT\r\n"
        "BEGIN:VEVENT\r\nSUMMARY:De 3 ori\r\nDTSTART;VALUE=DATE:20270521\r\nRRULE:FREQ=YEARLY;COUNT=3\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    anual, de3 = citeste("a.ics", ics.encode(), CATEGORII_EVENIMENT).randuri
    assert anual.repeta_anual and not anual.avertismente
    assert not de3.repeta_anual and de3.avertismente
