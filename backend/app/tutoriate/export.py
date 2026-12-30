"""Exportul propunerii de orar a tutoriatelor într-un fișier Excel (.xlsx), care se deschide și
în Google Sheets (încărcat în Drive → „Deschide cu Google Sheets”).

Foi: „Tutoriate” (un tutoriat pe rând: tutorii și contactul lor, sala necesară, 1–2 variante de
rezervă), „De gestionat manual” (materiile la care nu toți studenții pot ajunge la un tutoriat,
cu grupele rămase, pentru responsabili / CD-DD), „Grila” (săptămâna), „Acoperire” (pe materie)
și „Tutori” (contact, orele de practică de care mai au nevoie și ce ține fiecare). Exportă exact ședințele trimise: propunerea, cu ajustările făcute."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import AplicatieTutoriat, PozitieTutoriat, User
from ..db.vocabular import DURATA_SLOT_TUTORIAT
from ..domain.tutoriate import serii_lista
from . import schema as s
from .campanie import campania
from .date import incarca_instanta
from .planificare import Instanta, Sedinta, acoperire_pozitie, potriviri_engleza, potriviri_serie
from .rezerve import Rezerva, TutoriatPropus, propune

router = APIRouter()

NUME_ZI = {"Luni": "Luni", "Marti": "Marți", "Miercuri": "Miercuri", "Joi": "Joi", "Vineri": "Vineri"}
ANTET = Font(bold=True, color="FFFFFF")
FUNDAL_ANTET = PatternFill("solid", fgColor="1F3A5F")
SUS = Alignment(vertical="top", wrap_text=True)
ETICHETA_SALA = {"seminar": "Sală de seminar", "laborator": "Laborator"}
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True)
class InfoPozitie:
    specializare: str
    an_studiu: int
    serii: str


def _interval(slot: int) -> str:
    return f"{slot:02d}:00–{slot + DURATA_SLOT_TUTORIAT:02d}:00"


def _foaie(ws: Worksheet, antet: list[str], randuri: list[list], latimi: list[int]) -> None:
    ws.append(antet)
    for c in ws[1]:
        c.font, c.fill = ANTET, FUNDAL_ANTET
    for r in randuri:
        ws.append(r)
    for i, w in enumerate(latimi, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = SUS
    ws.freeze_panes = "A2"


@dataclass(frozen=True)
class Contact:
    email: str | None
    telefon: str | None
    ore_practica: int | None


def _varianta(z: str, sl: int) -> str:
    return f"{NUME_ZI.get(z, z)} {_interval(sl)}"


def _rezerva(v: Rezerva) -> str:
    return _varianta(v.zi, v.slot) + (f" (fără {', '.join(v.grupe_pierdute)})" if v.grupe_pierdute else "")


def _foaie_tutoriate(wb: Workbook, inst: Instanta, propuse: list[TutoriatPropus], info: dict[int, InfoPozitie],
                     contacte: dict[int, Contact]) -> None:
    pozitii = {p.id: p for p in inst.pozitii}
    randuri = []
    for t in propuse:
        p, i = pozitii.get(t.id_pozitie), info.get(t.id_pozitie)
        grupe = p.grupe if p else ()
        nume = [inst.tutori[x].nume if x in inst.tutori else "?" for x in t.tutori]
        contact = [" · ".join(v for v in (contacte.get(x, Contact(None, None, None)).telefon,
                                          contacte.get(x, Contact(None, None, None)).email) if v) for x in t.tutori]
        rezerve = [_rezerva(v) for v in t.rezerve] + ["", ""]
        randuri.append([
            NUME_ZI.get(t.zi, t.zi), _interval(t.slot), p.materie if p else "?", i.specializare if i else "",
            i.an_studiu if i else "", i.serii if i else "", "\n".join(nume), "\n".join(contact),
            ETICHETA_SALA[t.tip_sala], rezerve[0] or "—", rezerve[1] or "—",
            ", ".join(g.nume for g in grupe if (t.zi, t.slot) not in g.ocupat),
            ", ".join(g.nume for g in grupe if (t.zi, t.slot) in g.ocupat),
        ])
    _foaie(wb.active, ["Ziua", "Interval", "Materie", "Specializare", "An", "Serii", "Tutori (seria)", "Contact tutori",
                       "Sala necesară", "Varianta de rezervă 1", "Varianta de rezervă 2", "Grupe care pot veni",
                       "Grupe cu oră atunci"], randuri, [10, 13, 28, 12, 5, 10, 26, 34, 18, 20, 20, 40, 30])
    wb.active.title = "Tutoriate"


def _foaie_de_gestionat(wb: Workbook, inst: Instanta, sedinte: list[Sedinta], info: dict[int, InfoPozitie]) -> None:
    randuri = []
    for p in inst.pozitii:
        a = acoperire_pozitie(p, sedinte)
        if not a.grupe_neacoperite:
            continue
        i = info.get(p.id)
        motiv = "fără candidați" if not p.tutori else "grupele nu au o oră liberă în care să poată și tutorii"
        randuri.append([p.materie, i.specializare if i else "", i.an_studiu if i else "", motiv,
                        ", ".join(a.grupe_neacoperite), f"{a.procent:g}%"])
    if not randuri:
        randuri = [["Toți studenții pot ajunge la cel puțin un tutoriat.", "", "", "", "", ""]]
    _foaie(wb.create_sheet("De gestionat manual"), ["Materie", "Specializare", "An", "Motiv", "Grupe fără tutoriat",
                                                    "Studenți acoperiți"], randuri, [28, 12, 5, 44, 44, 12])


def scrie_xlsx(inst: Instanta, sedinte: list[Sedinta], info: dict[int, InfoPozitie], contacte: dict[int, Contact]) -> bytes:
    pozitii = {p.id: p for p in inst.pozitii}
    propuse = propune(inst, sedinte)
    wb = Workbook()
    _foaie_tutoriate(wb, inst, propuse, info, contacte)
    _foaie_de_gestionat(wb, inst, sedinte, info)

    grila = wb.create_sheet("Grila")
    celule: dict[tuple[str, int], list[str]] = defaultdict(list)
    for t in propuse:
        p = pozitii.get(t.id_pozitie)
        nume = ", ".join(inst.tutori[x].nume if x in inst.tutori else "?" for x in t.tutori)
        celule[(t.zi, t.slot)].append(f"{p.materie if p else '?'} ({t.tip_sala}) — {nume}")
    # zilele pe rânduri, orele (de început) pe coloane, ca în orarele site-ului (#51)
    _foaie(grila, ["Ziua", *[_interval(sl) for sl in inst.sloturi]],
           [[NUME_ZI.get(z, z), *["\n".join(celule[(z, sl)]) for sl in inst.sloturi]] for z in inst.zile],
           [10, *[30] * len(inst.sloturi)])

    acop = wb.create_sheet("Acoperire")
    randuri = []
    for p in inst.pozitii:
        a = acoperire_pozitie(p, sedinte)
        _cu, fara = potriviri_serie(inst, p, sedinte)
        _cu, fara_en = potriviri_engleza(inst, p, sedinte)
        i = info.get(p.id)
        randuri.append([
            p.materie, i.specializare if i else "", i.an_studiu if i else "", i.serii if i else "",
            sum(1 for t in propuse if t.id_pozitie == p.id), p.nr_tutoriate, f"{a.procent:g}%",
            ", ".join(a.grupe_neacoperite) or "—", ", ".join(fara) or "—", ", ".join(fara_en) or "—",
        ])
    _foaie(acop, ["Materie", "Specializare", "An", "Serii", "Tutoriate", "Cerute", "Studenți acoperiți",
                  "Grupe fără tutoriat", "Grupe fără tutore din seria lor", "Grupe în engleză fără tutore în engleză"],
           randuri, [28, 12, 5, 10, 10, 8, 12, 36, 36, 36])

    tut = wb.create_sheet("Tutori")
    pe_tutor: dict[int, list[TutoriatPropus]] = defaultdict(list)
    for t in propuse:
        for x in t.tutori:
            pe_tutor[x].append(t)
    randuri = []
    for tid, lista in sorted(pe_tutor.items(), key=lambda kv: inst.tutori[kv[0]].nume if kv[0] in inst.tutori else ""):
        t, c = inst.tutori.get(tid), contacte.get(tid, Contact(None, None, None))
        randuri.append([
            t.nume if t else "?", c.telefon or "", c.email or "", c.ore_practica if c.ore_practica is not None else "",
            len(lista), "; ".join(f"{pozitii[x.id_pozitie].materie} ({_varianta(x.zi, x.slot)})"
                                  for x in lista if x.id_pozitie in pozitii),
        ])
    _foaie(tut, ["Tutor (seria)", "Telefon", "Email", "Ore de practică necesare", "Tutoriate", "Ce ține"], randuri,
           [28, 16, 30, 12, 10, 80])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


@router.post("/campanie/{id_campanie}/export")
def exporta(id_campanie: int, body: s.VerificareMutare, db: Session = Depends(get_db)) -> Response:
    c = campania(db, id_campanie)
    inst = incarca_instanta(db, c)
    sedinte = [Sedinta(x.id_pozitie, x.id_tutor, x.zi, x.slot) for x in body.sedinte]
    info = {p.id_pozitie: InfoPozitie(p.specializare, p.an_studiu, ", ".join(serii_lista(p.serii)))
            for p in db.scalars(select(PozitieTutoriat).where(PozitieTutoriat.id_campanie == c.id_campanie))}
    ids = {x.id_tutor for x in sedinte}
    conturi = {u.id: u.email for u in db.scalars(select(User).where(User.id.in_(ids or {-1})))}
    contacte = {a.id_user: Contact(a.email_contact or conturi.get(a.id_user), a.telefon, a.ore_practica)
                for a in db.scalars(select(AplicatieTutoriat).where(AplicatieTutoriat.id_campanie == c.id_campanie))
                if a.id_user in ids}
    nume = f"tutoriate-{c.an_univ}-sem{c.semestru}.xlsx"
    return Response(
        scrie_xlsx(inst, sedinte, info, contacte), media_type=MIME_XLSX,
        headers={"Content-Disposition": f'attachment; filename="{nume}"'},
    )
