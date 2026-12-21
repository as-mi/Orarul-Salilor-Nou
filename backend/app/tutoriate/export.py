"""Exportul propunerii de orar a tutoriatelor într-un fișier Excel (.xlsx), care se deschide și
în Google Sheets (încărcat în Drive → „Deschide cu Google Sheets”).

Foi: „Tutoriate” (o ședință pe rând), „Grila” (săptămâna), „Acoperire” (pe materie) și „Tutori”
(încărcarea fiecăruia). Exportă exact ședințele trimise: propunerea, cu ajustările făcute."""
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
from ..db.models import PozitieTutoriat, User
from ..db.vocabular import DURATA_SLOT_TUTORIAT
from ..domain.tutoriate import serii_lista
from . import schema as s
from .campanie import campania
from .date import incarca_instanta
from .planificare import Instanta, Sedinta, acoperire_pozitie, potriviri_serie

router = APIRouter()

NUME_ZI = {"Luni": "Luni", "Marti": "Marți", "Miercuri": "Miercuri", "Joi": "Joi", "Vineri": "Vineri"}
ANTET = Font(bold=True, color="FFFFFF")
FUNDAL_ANTET = PatternFill("solid", fgColor="1F3A5F")
SUS = Alignment(vertical="top", wrap_text=True)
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


def scrie_xlsx(inst: Instanta, sedinte: list[Sedinta], info: dict[int, InfoPozitie], emailuri: dict[int, str | None]) -> bytes:
    pozitii = {p.id: p for p in inst.pozitii}
    ordine = sorted(sedinte, key=lambda x: (inst.zile.index(x.zi) if x.zi in inst.zile else 9, x.slot, x.id_pozitie))
    wb = Workbook()

    ws = wb.active
    ws.title = "Tutoriate"
    randuri = []
    for x in ordine:
        p, t, i = pozitii.get(x.id_pozitie), inst.tutori.get(x.id_tutor), info.get(x.id_pozitie)
        grupe = p.grupe if p else ()
        pot = [g.nume for g in grupe if (x.zi, x.slot) not in g.ocupat]
        nu_pot = [g.nume for g in grupe if (x.zi, x.slot) in g.ocupat]
        randuri.append([
            NUME_ZI.get(x.zi, x.zi), _interval(x.slot), p.materie if p else "?", i.specializare if i else "",
            i.an_studiu if i else "", i.serii if i else "", t.nume if t else "?", emailuri.get(x.id_tutor) or "",
            ", ".join(pot), ", ".join(nu_pot),
        ])
    _foaie(ws, ["Ziua", "Interval", "Materie", "Specializare", "An", "Serii", "Tutor (seria)", "Email tutor",
                "Grupe care pot veni", "Grupe cu oră atunci"], randuri, [10, 13, 28, 12, 5, 10, 26, 28, 40, 30])

    grila = wb.create_sheet("Grila")
    celule: dict[tuple[str, int], list[str]] = defaultdict(list)
    for x in ordine:
        p, t = pozitii.get(x.id_pozitie), inst.tutori.get(x.id_tutor)
        celule[(x.zi, x.slot)].append(f"{p.materie if p else '?'} — {t.nume if t else '?'}")
    _foaie(grila, ["Interval", *[NUME_ZI.get(z, z) for z in inst.zile]],
           [[_interval(sl), *["\n".join(celule[(z, sl)]) for z in inst.zile]] for sl in inst.sloturi],
           [13, *[34] * len(inst.zile)])

    acop = wb.create_sheet("Acoperire")
    randuri = []
    for p in inst.pozitii:
        a = acoperire_pozitie(p, sedinte)
        _cu, fara = potriviri_serie(inst, p, sedinte)
        i = info.get(p.id)
        randuri.append([
            p.materie, i.specializare if i else "", i.an_studiu if i else "", i.serii if i else "",
            sum(1 for x in sedinte if x.id_pozitie == p.id), p.nr_tutoriate, f"{a.procent:g}%",
            f"{a.prag}%" if a.prag is not None else "", ", ".join(a.grupe_neacoperite) or "—", ", ".join(fara) or "—",
        ])
    _foaie(acop, ["Materie", "Specializare", "An", "Serii", "Ședințe", "Cerute", "Studenți acoperiți", "Prag",
                  "Grupe fără tutoriat", "Grupe fără tutore din seria lor"], randuri, [28, 12, 5, 10, 9, 8, 12, 8, 36, 36])

    tut = wb.create_sheet("Tutori")
    pe_tutor: dict[int, list[Sedinta]] = defaultdict(list)
    for x in ordine:
        pe_tutor[x.id_tutor].append(x)
    randuri = []
    for tid, lista in sorted(pe_tutor.items(), key=lambda kv: inst.tutori[kv[0]].nume if kv[0] in inst.tutori else ""):
        t = inst.tutori.get(tid)
        randuri.append([
            t.nume if t else "?", emailuri.get(tid) or "", len(lista),
            "; ".join(f"{pozitii[x.id_pozitie].materie} ({NUME_ZI.get(x.zi, x.zi)} {_interval(x.slot)})"
                      for x in lista if x.id_pozitie in pozitii),
        ])
    _foaie(tut, ["Tutor (seria)", "Email", "Ședințe", "Ce ține"], randuri, [28, 30, 9, 80])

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
    emailuri = {u.id: u.email for u in db.scalars(select(User).where(User.id.in_(ids or {-1})))}
    nume = f"tutoriate-{c.an_univ}-sem{c.semestru}.xlsx"
    return Response(
        scrie_xlsx(inst, sedinte, info, emailuri), media_type=MIME_XLSX,
        headers={"Content-Disposition": f'attachment; filename="{nume}"'},
    )
