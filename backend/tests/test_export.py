"""Exportul orarului în calendar: frecvența reală, vacanțele, numele, personalizarea, abonamentele."""
from __future__ import annotations

from datetime import UTC, date, datetime
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo

from app.db.models import AbonamentCalendar, StructuraAn
from app.domain.personalizare import cheie
from app.public.export import nume_calendar

from .test_import import CSV
from .test_orar_public import _incarca

FUS = ZoneInfo("Europe/Bucharest")
LIBER = date(2026, 11, 30)  # luni, Sfântul Andrei
VACANTA = (date(2026, 12, 21), date(2027, 1, 3))


def _structura(db) -> None:
    """Anul 2026-2027 complet: semestrul 1 rupt de vacanța de iarnă, cu o zi liberă."""
    an = "2026-2027"
    for fel, sem, a, b in [
        ("didactica", 1, date(2026, 9, 28), date(2026, 12, 20)),
        ("vacanta", None, *VACANTA),
        ("didactica", 1, date(2027, 1, 4), date(2027, 1, 17)),
        ("sesiune", 1, date(2027, 1, 18), date(2027, 2, 7)),
        ("didactica", 2, date(2027, 2, 22), date(2027, 6, 4)),
        ("restante", None, date(2027, 6, 7), date(2027, 6, 13)),
        ("licenta", None, date(2027, 6, 14), date(2027, 7, 4)),
        ("liber", None, LIBER, LIBER),
    ]:
        db.add(StructuraAn(an_univ=an, fel=fel, semestru=sem, data_inceput=a, data_sfarsit=b))
    db.commit()


def _evenimente(ics: str) -> list[dict]:
    """VEVENT-urile, cu liniile despliate și data de început în ora României."""
    linii = ics.replace("\r\n ", "").split("\r\n")
    rezultat, curent = [], None
    for linie in linii:
        if linie == "BEGIN:VEVENT":
            curent = {}
        elif linie == "END:VEVENT":
            rezultat.append(curent)
            curent = None
        elif curent is not None and ":" in linie:
            k, v = linie.split(":", 1)
            curent[k] = v
    for e in rezultat:
        e["start"] = datetime.strptime(e["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC).astimezone(FUS)
    return rezultat


def _cere(client, **corp):
    return client.post("/api/export/calendar", json={"context": "grupa", "slug": "grupa-141", **corp})


def _materie(evenimente: list[dict], nume: str) -> list[dict]:
    return [e for e in evenimente if e["SUMMARY"].startswith(nume)]


def test_frecventa_reala_si_fara_vacante(client, db):
    _incarca(client)
    _structura(db)
    r = _cere(client)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/calendar")
    ev = _evenimente(r.text)

    # BD: laborator în săptămânile impare, doar „sapt 1-7” → săptămânile 1, 3, 5, 7
    bd = _materie(ev, "BD")
    assert len(bd) == 4
    assert all(e["start"].weekday() == 1 and e["start"].hour == 18 for e in bd)
    assert "săptămânile impare" in bd[0]["DESCRIPTION"] and "sapt 1-7" in bd[0]["DESCRIPTION"]
    # între două ședințe de BD sunt exact două săptămâni (fără vacanțe la început de semestru)
    zile = sorted(e["start"].date() for e in bd)
    assert all((b - a).days == 14 for a, b in zip(zile, zile[1:], strict=False))

    # cursul de luni: în fiecare săptămână, dar nu în ziua liberă și nu în vacanță
    geom = _materie(ev, "Geom&AlgLin")
    zile = {e["start"].date() for e in geom}
    assert LIBER not in zile
    assert not any(VACANTA[0] <= z <= VACANTA[1] for z in zile)
    assert len(geom) == 14 - 1  # 14 săptămâni, minus ziua liberă
    assert geom[0]["LOCATION"] == "Amf.501"
    # ora României, și iarna, și vara (DTSTART e în UTC)
    assert {e["start"].hour for e in geom} == {10}


def test_numele_calendarului_si_al_fisierului(client, db):
    _incarca(client)
    _structura(db)
    r = _cere(client, semigrupa="Gr_1")
    text = r.text.replace("\r\n ", "")
    assert "X-WR-CALNAME:G141 Gr1 · Orarul Sălilor ASMI" in text
    assert "\r\nNAME:G141 Gr1 · Orarul Sălilor ASMI" in text  # RFC 7986
    dispozitie = r.headers["content-disposition"]
    assert dispozitie.startswith('attachment; filename="G141 Gr1 - Orarul Salilor ASMI.ics"')
    assert unquote(dispozitie.split("filename*=UTF-8''")[1]) == "G141 Gr1 - Orarul Sălilor ASMI.ics"
    assert "X-WR-CALNAME:G141 · Orarul Sălilor ASMI" in _cere(client).text

    sala = client.post("/api/export/calendar", json={"context": "sala", "slug": "amf-501"})
    assert "X-WR-CALNAME:Amf.501 · Orarul Sălilor ASMI" in sala.text
    # pe orarul unei săli/al unui profesor, titlul spune și pentru cine e ora
    assert all("· " in e["SUMMARY"] for e in _evenimente(sala.text))


def test_nume_calendar():
    assert nume_calendar("grupa", "Grupa 141") == "G141 · Orarul Sălilor ASMI"
    assert nume_calendar("grupa", "Grupa 141", "Gr_2") == "G141 Gr2 · Orarul Sălilor ASMI"
    assert nume_calendar("grupa", "Master 410 (SAL)") == "Master 410 (SAL) · Orarul Sălilor ASMI"
    assert nume_calendar("profesor", "Popescu Andrei") == "Popescu Andrei · Orarul Sălilor ASMI"
    assert nume_calendar("meu", "Grupa 141", "Gr_1") == "Orarul meu · Orarul Sălilor ASMI"


def test_personalizarea_grupei(client, db):
    _incarca(client)
    _structura(db)
    orar = client.get("/api/orar/grupa/grupa-141").json()
    optional = next(a for a in orar["activitati"] if a["materie"] == "ProgFunc")
    # aceeași formulă ca `cheie()` din frontend/src/orar/Personalizare.tsx
    k = "|".join([optional["materie"], optional["tip"] or "", optional["zi"], optional["inceput"],
                  optional["sfarsit"], optional["semigrupa"] or ""])
    assert cheie(optional) == k
    assert cheie({**optional, "sectiune": "sgr_11"}) == k + "|sgr_11"

    assert _materie(_evenimente(_cere(client).text), "ProgFunc")
    ascuns = _evenimente(_cere(client, ascunse=[k]).text)
    assert not _materie(ascuns, "ProgFunc")
    assert _materie(ascuns, "Geom&AlgLin")  # cele care nu țin de pachete nu se pot ascunde


def test_fara_structura_anului_409(client):
    _incarca(client)
    r = _cere(client)
    assert r.status_code == 409 and "Structura anului" in r.json()["detail"]


def test_validarea_cererii(client, db):
    _incarca(client)
    _structura(db)
    assert client.post("/api/export/calendar", json={"context": "altceva", "slug": "x"}).status_code == 422
    assert _cere(client, ascunse=["x" * 301]).status_code == 422
    assert client.post("/api/export/calendar", json={"context": "grupa", "slug": "nu-exista"}).status_code == 404


def test_abonamentul(client, db):
    _incarca(client)
    _structura(db)
    corp = {"context": "grupa", "slug": "grupa-141", "ascunse": ["b", "a", "a"]}
    r = client.post("/api/export/abonamente", json=corp).json()
    assert r["url"].endswith(".ics") and r["webcal"].startswith("webcal://")
    # Google primește adresa webcal:// (cu https:// refuză abonarea)
    assert r["google"] == "https://calendar.google.com/calendar/r?cid=" + quote(r["webcal"], safe="")
    assert r["nume"] == "G141 · Orarul Sălilor ASMI"
    # aceeași alegere (în altă ordine) → același link, un singur rând
    r2 = client.post("/api/export/abonamente", json={**corp, "ascunse": ["a", "b"]}).json()
    assert r2["url"] == r["url"]
    assert db.query(AbonamentCalendar).count() == 1

    feed = client.get("/api/export/abonamente/" + r["url"].rsplit("/", 1)[1])
    assert feed.status_code == 200 and "attachment" not in feed.headers.get("content-disposition", "")
    assert {e["LOCATION"] for e in _materie(_evenimente(feed.text), "BD")} == {"L.410"}

    # orarul se schimbă după abonare (laboratorul mutat): feed-ul arată orarul nou
    nou = CSV.replace("Marti,18-20,Stan F,BD,Lab,SI,sapt 1-7,Gr_1,L-410", "Marti,18-20,Stan F,BD,Lab,SI,sapt 1-7,Gr_1,L-411")
    assert client.post(
        "/api/admin/incarcare/aplica", data={"an": "2026-2027", "semestru": "1"},
        files={"fisier": ("o.csv", nou.encode(), "text/csv")},
    ).status_code == 200
    feed = client.get("/api/export/abonamente/" + r["url"].rsplit("/", 1)[1])
    assert {e["LOCATION"] for e in _materie(_evenimente(feed.text), "BD")} == {"L.411"}

    assert client.get("/api/export/abonamente/necunoscut-dar-destul-de-lung.ics").status_code == 404
    assert client.get("/api/export/abonamente/x.ics").status_code == 404


def test_pe_toata_ziua(client, db):
    _incarca(client)
    _structura(db)
    r = _cere(client, toata_ziua=True)
    assert r.status_code == 200, r.text
    text = r.text.replace("\r\n ", "")
    assert "DTSTART;VALUE=DATE:" in text and "DTSTART:" not in text
    # aceleași zile ca exportul obișnuit, cu ora (și sala) în titlu
    geom = [e for e in text.split("BEGIN:VEVENT")[1:] if "Geom&AlgLin" in e]
    assert len(geom) == 13
    assert "SUMMARY:10:00–12:00 Geom&AlgLin (curs) · Amf.501" in geom[0]

    # abonamentul ține minte alegerea; e alt link decât varianta cu ore
    corp = {"context": "grupa", "slug": "grupa-141"}
    cu_ore = client.post("/api/export/abonamente", json=corp).json()
    zi = client.post("/api/export/abonamente", json={**corp, "toata_ziua": True}).json()
    assert zi["url"] != cu_ore["url"]
    feed = client.get("/api/export/abonamente/" + zi["url"].rsplit("/", 1)[1]).text
    assert "DTSTART;VALUE=DATE:" in feed and "DTSTART:" not in feed
