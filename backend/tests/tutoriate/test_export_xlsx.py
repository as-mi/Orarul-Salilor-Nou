"""Exportul propunerii de orar în Excel (.xlsx, se deschide și în Google Sheets)."""
from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from .conftest import URL
from .test_aplicare import recrutare  # noqa: F401
from .test_publicare import _fixate, _ruleaza
from .test_rulari import selectie  # noqa: F401


def test_exportul_are_foile_si_sedintele_propunerii(client, selectie):  # noqa: F811
    cid = selectie["campanie"]
    sedinte = _fixate(_ruleaza(client, cid))
    r = client.post(f"{URL}/campanie/{cid}/export", json={"sedinte": sedinte})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert 'filename="tutoriate-2026-2027-sem1.xlsx"' in r.headers["content-disposition"]
    wb = load_workbook(BytesIO(r.content))
    assert wb.sheetnames == ["Tutoriate", "De gestionat manual", "Grila", "Acoperire", "Tutori"]
    antet = [c.value for c in wb["Tutoriate"][1]]
    assert {"Tutori (seria)", "Contact tutori", "Sala necesară", "Varianta de rezervă 1", "Varianta de rezervă 2"} <= set(antet)
    tut = list(wb["Tutoriate"].iter_rows(min_row=2, values_only=True))
    assert all(row[antet.index("Sala necesară")] == "Sală de seminar" for row in tut)
    assert all("0722 123 456" in row[antet.index("Contact tutori")] for row in tut)
    assert [c.value for c in wb["Tutori"][1]][3] == "Ore de practică necesare"
    assert sorted(row[2] for row in tut) == ["Analiza", "ProgAlgo"]
    assert len(list(wb["Acoperire"].iter_rows(min_row=2))) == 2
    # zilele pe rânduri (#51), începuturile 8, 9, …, 19 pe coloane (#46)
    assert len(list(wb["Grila"].iter_rows(min_row=2))) == 5 and wb["Grila"].max_column == 13


def test_exportul_cere_responsabil(client, selectie, fa_cookie):  # noqa: F811
    from .conftest import ca

    ca(client, fa_cookie(False, sub="oarecine"))
    assert client.post(f"{URL}/campanie/{selectie['campanie']}/export", json={"sedinte": []}).status_code == 403
