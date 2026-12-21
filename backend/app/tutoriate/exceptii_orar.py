"""Excepțiile și anunțurile tutoriatelor în forma activităților din orar (JSON), și excepțiile
înapoi, pentru exportul în calendar. Modul fără dependențe de restul pachetului: îl importă `public/orar.py`."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Sala, TutoriatAnunt, TutoriatExceptie
from ..domain.sedinte_tutoriat import ExceptieSedinta


def _hm(t: time | None) -> str | None:
    return t.strftime("%H:%M") if t else None


def exceptii_tutoriate(db: Session, ids: list[int]) -> dict[int, list[dict]]:
    if not ids:
        return {}
    rez: dict[int, list[dict]] = defaultdict(list)
    rows = db.execute(
        select(TutoriatExceptie, Sala.nume).outerjoin(Sala, Sala.id_sala == TutoriatExceptie.id_sala_noua)
        .where(TutoriatExceptie.id_tutoriat.in_(ids)).order_by(TutoriatExceptie.data)
    )
    for e, sala in rows:
        rez[e.id_tutoriat].append({
            "data": e.data.isoformat(), "fel": e.fel, "data_noua": e.data_noua.isoformat() if e.data_noua else None,
            "inceput_nou": _hm(e.ora_inceput_noua), "sfarsit_nou": _hm(e.ora_sfarsit_noua), "sala_noua": sala, "motiv": e.motiv,
        })
    return dict(rez)


#: Cât timp un anunț e „nou” (insigna din orar).
ZILE_ANUNT_NOU = 7


def anunturi_noi(db: Session, ids: list[int], acum: datetime | None = None) -> set[int]:
    """Tutoriatele cu un anunț din ultimele 7 zile."""
    if not ids:
        return set()
    prag = (acum or datetime.now()) - timedelta(days=ZILE_ANUNT_NOU)
    return set(db.scalars(select(TutoriatAnunt.id_tutoriat).where(
        TutoriatAnunt.id_tutoriat.in_(ids), TutoriatAnunt.creat_la >= prag,
    )))


def anulat_in_saptamana(exceptii: list[dict], luni: date) -> bool:
    """Ședința din săptămâna care începe lunea `luni` e anulată sau mutată în altă săptămână."""
    duminica = luni + timedelta(days=6)
    for e in exceptii:
        d = date.fromisoformat(e["data"])
        if luni <= d <= duminica:
            if e["fel"] == "anulat":
                return True
            nou = date.fromisoformat(e["data_noua"]) if e.get("data_noua") else None
            return nou is None or not luni <= nou <= duminica
    return False


def exceptie_in_saptamana(exceptii: list[dict], luni: date) -> str | None:
    """„anulat” sau „mutat”, dacă ședința din săptămâna care începe lunea `luni` e schimbată."""
    duminica = luni + timedelta(days=6)
    return next((e["fel"] for e in exceptii if luni <= date.fromisoformat(e["data"]) <= duminica), None)


def din_activitate(exceptii: list[dict] | None) -> list[ExceptieSedinta]:
    return [
        ExceptieSedinta(
            date.fromisoformat(e["data"]), e["fel"], date.fromisoformat(e["data_noua"]) if e.get("data_noua") else None,
            time.fromisoformat(e["inceput_nou"]) if e.get("inceput_nou") else None,
            time.fromisoformat(e["sfarsit_nou"]) if e.get("sfarsit_nou") else None, e.get("sala_noua"),
        )
        for e in exceptii or []
    ]
