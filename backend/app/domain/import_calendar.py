"""Importul în Calendarul ASMI: citește un fișier CSV (modelul nostru sau exportul Google Calendar)
sau ICS (orice calendar) și scoate rândurile de evenimente, fără să atingă baza.

Fiecare rând are numărul lui din fișier (linia din CSV, al câtelea eveniment din ICS), ca erorile
să poată fi găsite. Orele sunt ale României: un ICS cu ore în UTC sau în alt fus e convertit.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FUS = ZoneInfo("Europe/Bucharest")

#: Numele acceptate pentru fiecare coloană (fără diacritice, cu litere mici).
COLOANE = {
    "titlu": ("titlu", "title", "subject", "summary", "nume", "eveniment"),
    "data": ("data", "data inceput", "start date", "date"),
    "ora_inceput": ("ora inceput", "ora", "start time"),
    "data_sfarsit": ("data sfarsit", "end date"),
    "ora_sfarsit": ("ora sfarsit", "end time"),
    "toata_ziua": ("toata ziua", "all day event", "all day"),
    "categorie": ("categorie", "category"),
    "loc": ("loc", "locatie", "location", "adresa"),
    "link": ("link", "url"),
    "descriere": ("descriere", "description"),
    # cine îl vede: gol = toată lumea; vezi `public_din` în app/admin/calendar.py
    "public": ("public", "cine il vede", "vizibil pentru", "pentru"),
    # #rrggbb (sau rrggbb / #rgb); gol = culoarea categoriei
    "culoare": ("culoare", "color", "colour"),
    # da / nu (gol = nu)
    "repeta_anual": ("repeta anual", "se repeta anual", "anual", "in fiecare an", "yearly"),
}
MODEL_CSV = (
    "titlu,data,ora_inceput,data_sfarsit,ora_sfarsit,categorie,loc,link,descriere,public,culoare,repeta_anual\r\n"
    '"Atelier Git pentru începători",2027-03-10,18:00,,20:00,activitate,Amf. Stoilow,https://asmi.ro,"Adu laptopul. Coloana public goală: îl vede toată lumea.",,,\r\n'
    '"Înscrieri voluntari",2027-03-01,,2027-03-15,,inscriere,,https://asmi.ro,"Fără oră: toată ziua, de la data la data_sfarsit.",conectati,,\r\n'
    '"Termen proiecte",2027-04-05,23:59,,,termen,,,"Doar ora de început: evenimentul nu are oră de final.",studenti,,\r\n'
    '"Ședință de departament",11.04.2027,19:30,,21:00,sedinta,https://meet.google.com/abc-defg-hij,,"Un link pus la loc face evenimentul online.","voluntari:design-pr;educational",,\r\n'
    '"Ieșire cu voluntarii",2027-05-02,10:00,,18:00,iesire,Parcul Herăstrău,,"public: voluntari (toți), cddd, conectati, studenti sau voluntari:departamente",voluntari,,\r\n'
    '"Ziua ASMI",2027-05-20,,,,activitate,,,"culoare: #rrggbb (gol = a categoriei); repeta_anual: da = apare în fiecare an la aceeași dată",,#f472b6,da\r\n'
)


@dataclass
class Rand:
    rand: int
    titlu: str
    inceput: datetime
    sfarsit: datetime
    toata_ziua: bool = False
    fara_sfarsit: bool = False
    categorie: str = "activitate"
    loc: str | None = None
    link: str | None = None
    descriere: str | None = None
    #: coloana „public”, așa cum e scrisă (gol = toată lumea)
    public: str = ""
    #: #rrggbb cu litere mici sau None (culoarea categoriei)
    culoare: str | None = None
    repeta_anual: bool = False
    avertismente: list[str] = field(default_factory=list)


@dataclass
class Rezultat:
    randuri: list[Rand] = field(default_factory=list)
    erori: list[tuple[int, str]] = field(default_factory=list)


class EroareFisier(ValueError):
    """Fișierul întreg nu se poate citi (nu doar un rând)."""


def _simplu(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.strip().lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).replace("_", " ").split())


def _text(continut: bytes) -> str:
    for cod in ("utf-8-sig", "cp1250"):
        try:
            return continut.decode(cod)
        except UnicodeDecodeError:
            continue
    raise EroareFisier("fișierul nu e text (UTF-8)")


def citeste(nume: str, continut: bytes, categorii: dict[str, str]) -> Rezultat:
    text = _text(continut)
    if not text.strip():
        raise EroareFisier("fișierul e gol")
    if nume.lower().endswith(".ics") or text.lstrip().upper().startswith("BEGIN:VCALENDAR"):
        return _ics(text)
    if nume.lower().endswith((".csv", ".txt")):
        return _csv(text, categorii)
    raise EroareFisier("doar fișiere .csv sau .ics")


# ------------------------------------------------------------------ CSV


def _data(v: str) -> date:
    v = v.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"data „{v}” nu e înțeleasă (scrie 2027-03-10 sau 10.03.2027)")


def _ora(v: str) -> time:
    v = v.strip().upper().replace(".", ":")
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p", "%H"):
        try:
            return datetime.strptime(v, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"ora „{v}” nu e înțeleasă (scrie 18:00)")


def _da(v: str) -> bool:
    return _simplu(v) in ("da", "true", "1", "x", "yes")


def _culoare(v: str) -> str | None:
    s = v.strip().lower().lstrip("#")
    if not s:
        return None
    if re.fullmatch(r"[0-9a-f]{3}", s):
        s = "".join(c * 2 for c in s)
    if not re.fullmatch(r"[0-9a-f]{6}", s):
        raise ValueError(f"culoarea „{v.strip()}” nu e înțeleasă (scrie de forma #f472b6)")
    return f"#{s}"


def _da_nu(v: str, camp: str) -> bool:
    s = _simplu(v)
    if s in ("", "nu", "false", "0", "no"):
        return False
    if s in ("da", "true", "1", "x", "yes", "anual"):
        return True
    raise ValueError(f"{camp}: scrie „da” sau „nu”, nu „{v.strip()}”")


def _categorie(v: str, categorii: dict[str, str]) -> str:
    if not v.strip():
        return "activitate"
    s = _simplu(v)
    for cheie, eticheta in categorii.items():
        if s in (_simplu(cheie), _simplu(eticheta)):
            return cheie
    raise ValueError(f"categoria „{v.strip()}” nu există (" + ", ".join(categorii) + ")")


def _csv(text: str, categorii: dict[str, str]) -> Rezultat:
    prima = text.split("\n", 1)[0]
    # Excelul românesc salvează cu „;”; Google și modelul nostru cu „,”
    separator = max((";", ",", "\t"), key=prima.count)
    cititor = csv.reader(io.StringIO(text), delimiter=separator)
    cap = next(cititor)
    index: dict[str, int] = {}
    for i, nume in enumerate(cap):
        s = _simplu(nume)
        for camp, variante in COLOANE.items():
            if s in variante and camp not in index:
                index[camp] = i
    lipsa = [c for c in ("titlu", "data") if c not in index]
    if lipsa:
        raise EroareFisier(
            "lipsesc coloanele " + ", ".join(f"„{c}”" for c in lipsa) + "; descarcă modelul ca să vezi capul de tabel"
        )
    rez = Rezultat()
    for nr, valori in enumerate(cititor, start=2):
        if not any(v.strip() for v in valori):
            continue

        def ia(camp: str, valori: list[str] = valori) -> str:
            i = index.get(camp)
            return valori[i].strip() if i is not None and i < len(valori) else ""

        try:
            rez.randuri.append(_din_csv(nr, ia, categorii))
        except ValueError as e:
            rez.erori.append((nr, str(e)))
    return rez


def _din_csv(nr: int, ia, categorii: dict[str, str]) -> Rand:
    titlu = " ".join(ia("titlu").split())
    if not titlu:
        raise ValueError("lipsește titlul")
    zi = _data(ia("data"))
    zi_final = _data(ia("data_sfarsit")) if ia("data_sfarsit") else zi
    ora_a, ora_b = ia("ora_inceput"), ia("ora_sfarsit")
    r = Rand(nr, titlu, datetime.combine(zi, time.min), datetime.combine(zi_final, time(23, 59)))
    if _da(ia("toata_ziua")) or not ora_a:
        r.toata_ziua = True
    else:
        r.inceput = datetime.combine(zi, _ora(ora_a))
        if ora_b:
            r.sfarsit = datetime.combine(zi_final, _ora(ora_b))
        elif zi_final == zi:
            # doar ora de început: evenimentul „se termină când începe” (de ex. un termen)
            r.fara_sfarsit, r.sfarsit = True, r.inceput
    r.categorie = _categorie(ia("categorie"), categorii)
    r.loc = ia("loc") or None
    r.link = ia("link") or None
    r.descriere = ia("descriere") or None
    r.public = ia("public")
    r.culoare = _culoare(ia("culoare"))
    r.repeta_anual = _da_nu(ia("repeta_anual"), "repeta_anual")
    return r


# ------------------------------------------------------------------ ICS


def _linii_ics(text: str) -> list[str]:
    # o linie lungă continuă pe următoarea, care începe cu spațiu sau tab (RFC 5545 §3.1)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n[ \t]", "", text).split("\n")


def _valoare_ics(v: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), v).strip()


def _moment(param: dict[str, str], v: str) -> tuple[datetime, bool]:
    """(ora României, fără fus; e o zi întreagă)."""
    v = v.strip()
    if param.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", v):
        return datetime.strptime(v[:8], "%Y%m%d"), True
    m = re.fullmatch(r"(\d{8}T\d{4})\d{0,2}(Z?)", v)
    if not m:
        raise ValueError(f"data „{v}” nu e înțeleasă")
    ora = datetime.strptime(m.group(1), "%Y%m%dT%H%M")
    if m.group(2):
        ora = ora.replace(tzinfo=ZoneInfo("UTC"))
    elif "TZID" in param:
        try:
            ora = ora.replace(tzinfo=ZoneInfo(param["TZID"].strip('"')))
        except (ZoneInfoNotFoundError, ValueError):
            pass  # fus necunoscut (de ex. un nume Windows): ora rămâne cum e scrisă
    if ora.tzinfo is not None:
        ora = ora.astimezone(FUS).replace(tzinfo=None)
    return ora, False


def _durata(v: str) -> timedelta:
    m = re.fullmatch(r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m:
        raise ValueError(f"durata „{v}” nu e înțeleasă")
    s, z, h, mi, se = (int(x or 0) for x in m.groups())
    return timedelta(weeks=s, days=z, hours=h, minutes=mi, seconds=se)


Proprietati = dict[str, tuple[dict[str, str], str]]


def _ics(text: str) -> Rezultat:
    rez = Rezultat()
    eveniment: Proprietati | None = None
    nr = 0
    adancime = 0  # VALARM și altele din interiorul unui VEVENT nu sunt ale evenimentului
    for linie in _linii_ics(text):
        sus = linie.strip().upper()
        if sus == "BEGIN:VEVENT":
            nr += 1
            eveniment, adancime = {}, 0
            continue
        if eveniment is None:
            continue
        if sus.startswith("BEGIN:"):
            adancime += 1
            continue
        if sus.startswith("END:") and sus != "END:VEVENT":
            adancime -= 1
            continue
        if sus == "END:VEVENT":
            try:
                if (r := _din_ics(nr, eveniment)) is not None:
                    rez.randuri.append(r)
            except ValueError as e:
                rez.erori.append((nr, str(e)))
            eveniment = None
            continue
        if adancime:
            continue
        cap, _, valoare = linie.partition(":")
        nume, *parametri = cap.split(";")
        param = {}
        for p in parametri:
            k, _, v = p.partition("=")
            param[k.upper()] = v
        eveniment.setdefault(nume.upper(), (param, valoare))
    if nr == 0:
        raise EroareFisier("fișierul .ics nu are niciun eveniment")
    return rez


def _din_ics(nr: int, ev: Proprietati) -> Rand | None:
    text = lambda k: _valoare_ics(ev.get(k, ({}, ""))[1])  # noqa: E731
    if text("STATUS").upper() == "CANCELLED":
        return None
    titlu = " ".join(text("SUMMARY").split())
    if not titlu:
        raise ValueError("evenimentul nu are titlu")
    if "DTSTART" not in ev:
        raise ValueError(f"„{titlu}” nu are dată de început")
    inceput, zi_intreaga = _moment(*ev["DTSTART"])
    r = Rand(nr, titlu, inceput, inceput, toata_ziua=zi_intreaga)
    if "DTEND" in ev:
        sfarsit: datetime | None = _moment(*ev["DTEND"])[0]
    elif "DURATION" in ev:
        sfarsit = inceput + _durata(ev["DURATION"][1])
    else:
        sfarsit = None
    if zi_intreaga:
        # într-un ICS, sfârșitul unei zile întregi e ziua de după (exclusiv)
        ultima = (sfarsit - timedelta(days=1)).date() if sfarsit and sfarsit.date() > inceput.date() else inceput.date()
        r.sfarsit = datetime.combine(ultima, time(23, 59))
    elif sfarsit is None or sfarsit <= inceput:
        r.fara_sfarsit = True
    else:
        r.sfarsit = sfarsit
    r.descriere = text("DESCRIPTION") or None
    r.loc = text("LOCATION") or None
    r.link = text("URL") or None
    if "RRULE" in ev:
        regula = {k.upper(): v.upper() for k, _, v in (p.partition("=") for p in ev["RRULE"][1].split(";"))}
        # „în fiecare an, la nesfârșit” (zilele de naștere, aniversările din Google Calendar) = repetare anuală
        if regula.get("FREQ") == "YEARLY" and regula.get("INTERVAL", "1") == "1" and not ({"COUNT", "UNTIL"} & regula.keys()):
            r.repeta_anual = True
        else:
            r.avertismente.append("se repetă: se importă doar prima apariție")
    return r
