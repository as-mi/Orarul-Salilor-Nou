"""Rulările planificării tutoriatelor, pe tiparul worker-ului generatorului: coada e tabela
TUTORIAT_PLANIFICARE (SELECT … FOR UPDATE SKIP LOCKED). Le execută serviciul `generator`
(`app/generator/worker.py` ia și din coada aceasta când nu are rulări de orar)."""
from __future__ import annotations

import json
import time
from datetime import datetime

from sqlalchemy import select, update

from ..db.engine import sesiune
from ..db.models import CampanieTutoriate, TutoriatPlanificare
from .date import ca_rezultat, incarca_instanta
from .planificare import Sedinta, planifica


def _acum() -> datetime:
    return datetime.now().replace(microsecond=0)


def ia_rulare() -> int | None:
    with sesiune() as db:
        r = db.scalar(
            select(TutoriatPlanificare).where(TutoriatPlanificare.stare == "in_asteptare")
            .order_by(TutoriatPlanificare.id).with_for_update(skip_locked=True).limit(1)
        )
        if r is None:
            return None
        r.stare, r.pornit_la, r.progres = "ruleaza", _acum(), 5
        db.commit()
        return r.id


def _scrie(id_rulare: int, **valori: object) -> None:
    with sesiune() as db:
        db.execute(update(TutoriatPlanificare).where(TutoriatPlanificare.id == id_rulare).values(**valori))
        db.commit()


class _Anulare:
    """Anularea citită din bază cel mult o dată pe secundă."""

    def __init__(self, id_rulare: int) -> None:
        self.id, self._ultima, self._anulat = id_rulare, 0.0, False

    def __call__(self) -> bool:
        if not self._anulat and time.monotonic() - self._ultima >= 1.0:
            self._ultima = time.monotonic()
            with sesiune() as db:
                self._anulat = bool(db.scalar(select(TutoriatPlanificare.anulare).where(TutoriatPlanificare.id == self.id)))
        return self._anulat


def executa(id_rulare: int) -> None:
    """Execută rularea; orice eroare (și la încărcarea datelor) o lasă `esuata`, nu „în desfășurare”."""
    anulat = _Anulare(id_rulare)
    try:
        with sesiune() as db:
            r = db.get(TutoriatPlanificare, id_rulare)
            c = db.get(CampanieTutoriate, r.id_campanie)
            fixate = [Sedinta(**f) for f in json.loads(r.fixate or "[]")]
            inst = incarca_instanta(db, c, fixate)
            limita = r.limita_secunde
        _scrie(id_rulare, progres=20, mesaj="se caută o planificare")
        rez = planifica(inst, timp=float(limita), anulat=anulat)
    except Exception as e:  # noqa: BLE001
        _scrie(id_rulare, stare="esuata", progres=100, terminat_la=_acum(), mesaj=f"eroare internă: {e}"[:500])
        return
    stare = "anulata" if anulat() else "terminata"
    _scrie(
        id_rulare, stare=stare, progres=100, terminat_la=_acum(),
        # mesajul complet rămâne în rezultat; coloana MESAJ are 500 de caractere
        mesaj=(("anulată; " if stare == "anulata" else "") + (rez.mesaj or ("gata" if rez.fezabil else "fără soluție")))[:500],
        rezultat=ca_rezultat(inst, rez).model_dump_json(),
    )


def repara_ramase() -> None:
    """Rulările rămase „în desfășurare” după o oprire a worker-ului nu mai au pe nimeni."""
    with sesiune() as db:
        db.execute(update(TutoriatPlanificare).where(TutoriatPlanificare.stare == "ruleaza")
                   .values(stare="esuata", terminat_la=_acum(), mesaj="worker-ul a fost repornit"))
        db.commit()


def ia_si_executa() -> bool:
    """Execută o rulare din coadă, dacă există; True = a executat ceva."""
    id_rulare = ia_rulare()
    if id_rulare is None:
        return False
    executa(id_rulare)
    return True
