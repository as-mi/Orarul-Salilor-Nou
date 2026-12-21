"""Worker-ul generatorului: ia rulări din coada GEN_RULARE (SELECT … FOR UPDATE SKIP LOCKED),
le execută una câte una, scrie progresul și rezultatul, salvează varianta.

    python -m app.generator.worker
"""
from __future__ import annotations

import json
import logging
import os
import time
import traceback
from datetime import datetime

from sqlalchemy import select, update

from ..db.engine import sesiune
from ..db.models import GenRulare, GenVarianta
from ..tutoriate import worker as tutoriate
from .conflicte import diagnosticheaza
from .date import citeste_varianta, incarca_instanta, salveaza_varianta, vecinatate
from .instanta import Config, Plasare
from .preverificari import preverifica
from .rezolva import BlocareP, genereaza

log = logging.getLogger("generator")
FIRE_MAX = int(os.environ.get("ORAR_GENERATOR_FIRE", "8"))


def _acum() -> datetime:
    return datetime.now().replace(microsecond=0)


def ia_rulare() -> int | None:
    with sesiune() as db:
        r = db.scalar(
            select(GenRulare)
            .where(GenRulare.stare == "in_asteptare")
            .order_by(GenRulare.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if r is None:
            return None
        r.stare, r.pornita_la = "ruleaza", _acum()
        db.commit()
        return r.id


def _scrie(id_rulare: int, **valori: object) -> None:
    with sesiune() as db:
        db.execute(update(GenRulare).where(GenRulare.id == id_rulare).values(**valori))
        db.commit()


class _Legatura:
    """Progresul scris și anularea citită cel mult o dată pe secundă."""

    def __init__(self, id_rulare: int) -> None:
        self.id = id_rulare
        self._ultima_scriere = 0.0
        self._ultima_citire = 0.0
        self._anulat = False

    def progres(self, info: dict) -> None:
        if time.monotonic() - self._ultima_scriere < 1.0 and info.get("etapa") != "gata":
            return
        self._ultima_scriere = time.monotonic()
        _scrie(self.id, progres=json.dumps(info, ensure_ascii=False))

    def anulat(self) -> bool:
        if not self._anulat and time.monotonic() - self._ultima_citire >= 1.0:
            self._ultima_citire = time.monotonic()
            with sesiune() as db:
                self._anulat = bool(db.scalar(select(GenRulare.anulare).where(GenRulare.id == self.id)))
        return self._anulat


def executa(id_rulare: int) -> None:
    leg = _Legatura(id_rulare)
    with sesiune() as db:
        r = db.get(GenRulare, id_rulare)
        assert r is not None
        cfg_dict = json.loads(r.config or "{}")
        cfg = Config.din_dict(cfg_dict)
        timp = float(cfg_dict.get("timp", 300))
        fire = max(1, min(FIRE_MAX, int(cfg_dict.get("fire", FIRE_MAX))))
        saminta = int(cfg_dict.get("saminta", 0))
        inst = incarca_instanta(db, r.id_perioada, cfg)
        baza: dict[int, Plasare] = {}
        blocari: dict[int, BlocareP] = {}
        bl: dict = {}
        nume_baza = None
        if r.id_varianta_baza:
            baza, bl = citeste_varianta(db, r.id_varianta_baza)
            blocari = {a: BlocareP(b.timp, b.sala) for a, b in bl.items()}
            v = db.get(GenVarianta, r.id_varianta_baza)
            nume_baza = v.nume if v else None

        if r.fel == "diagnostic":
            blocari_timp = {a: Plasare(*baza[a].timp()) for a, b in blocari.items() if b.timp and a in baza}
            leg.progres({"etapa": "diagnostic", "timp": 0, "cost": None, "margine": None, "istoric": []})
            pre = [c.ca_dict() for c in preverifica(inst, blocari_timp)]
            conf = diagnosticheaza(inst, blocari_timp=blocari_timp, timp=timp, fire=fire, anulat=leg.anulat)
            rezultat = {"stare": "diagnostic", "mesaj": conf["mesaj"], "preverificari": pre, "conflicte": conf}
            _scrie(id_rulare, stare="terminata", terminata_la=_acum(), rezultat=json.dumps(rezultat, ensure_ascii=False))
            return

        reopt = r.fel == "reoptimizare"
        vec = vecinatate(db, inst, baza, cfg_dict.get("vecinatate")) if reopt else None
        rez = genereaza(
            inst,
            timp=timp,
            fire=fire,
            saminta=saminta,
            baza=baza,
            blocari=blocari,
            vecinatate=vec,
            referinta=baza if reopt else None,
            progres=leg.progres,
            anulat=leg.anulat,
            porneste_din_baza=reopt,
        )
        id_var = None
        if rez.plasari and rez.evaluare is not None:
            if reopt:
                nume = f"Re-optimizare #{id_rulare}" + (f" din „{nume_baza}”" if nume_baza else "")
            else:
                nume = f"Generare #{id_rulare}"
            # blocările variantei de bază rămân pe varianta nouă
            v = salveaza_varianta(
                db, r.id_perioada, nume, "generator", rez.plasari, rez.evaluare, blocari=bl,
                extra={"stare_generare": rez.stare, "config": cfg.ca_dict()},
            )
            id_var = v.id
            db.commit()
        rezultat = {
            "stare": rez.stare,
            "mesaj": rez.mesaj,
            "preverificari": [c.ca_dict() for c in rez.preverificari],
            "conflicte": rez.conflicte,
            "etape": rez.etape,
            "cost": rez.evaluare.cost if rez.evaluare else None,
        }
        stare = {"anulat": "anulata", "imposibil": "esuata", "fara_solutie": "esuata"}.get(rez.stare, "terminata")
        _scrie(
            id_rulare, stare=stare, terminata_la=_acum(), id_varianta_rezultat=id_var,
            rezultat=json.dumps(rezultat, ensure_ascii=False),
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # rulările rămase „în desfășurare” după o oprire a worker-ului nu mai au pe nimeni
    while True:
        try:
            with sesiune() as db:
                db.execute(
                    update(GenRulare)
                    .where(GenRulare.stare == "ruleaza")
                    .values(stare="esuata", terminata_la=_acum(), rezultat=json.dumps({"mesaj": "worker-ul a fost repornit"}))
                )
                db.commit()
            tutoriate.repara_ramase()
            break
        except Exception:  # noqa: BLE001 - baza poate să nu fie încă pregătită (migrările)
            log.info("aștept baza de date…")
            time.sleep(3)
    log.info("generatorul așteaptă rulări (fire: %s)", FIRE_MAX)
    while True:
        try:
            id_rulare = ia_rulare()
        except Exception:  # noqa: BLE001
            log.exception("nu pot citi coada")
            time.sleep(5)
            continue
        if id_rulare is None:
            # fără rulări de orar: planificările tutoriatelor (aceeași coadă, alt tabel)
            try:
                if tutoriate.ia_si_executa():
                    continue
            except Exception:  # noqa: BLE001
                log.exception("planificarea tutoriatelor a eșuat")
            time.sleep(2)
            continue
        log.info("rularea %s pornește", id_rulare)
        try:
            executa(id_rulare)
            log.info("rularea %s s-a terminat", id_rulare)
        except Exception as e:  # noqa: BLE001
            log.exception("rularea %s a eșuat", id_rulare)
            _scrie(
                id_rulare, stare="esuata", terminata_la=_acum(),
                rezultat=json.dumps({"mesaj": f"eroare internă: {e}", "detalii": traceback.format_exc()[-2000:]}, ensure_ascii=False),
            )


if __name__ == "__main__":
    main()
