"""Rularea generatorului din linia de comandă, pentru măsurători pe datele reale.

    python -m app.generator.cli --perioada 2026-2027/1 --limita 300 [--salveaza] [--preia]
"""
from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import select

from ..db.engine import sesiune
from ..db.models import GenVarianta, Perioada
from .date import citeste_varianta, incarca_instanta, preia_din_orar, salveaza_varianta
from .instanta import Config
from .rezolva import genereaza
from .verificare import evalueaza


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perioada", required=True, help="AN/SEMESTRU, de exemplu 2026-2027/1")
    ap.add_argument("--limita", type=float, default=120)
    ap.add_argument("--fire", type=int, default=8)
    ap.add_argument("--saminta", type=int, default=0)
    ap.add_argument("--fara-lns", action="store_true")
    ap.add_argument("--preia", action="store_true", help="preia întâi cerințele din orarul publicat")
    ap.add_argument("--salveaza", action="store_true")
    ap.add_argument("--config", default="{}", help="JSON: max_ore_zi, ponderi, elastic, dezactivate")
    args = ap.parse_args()
    an, sem = args.perioada.split("/")
    db = sesiune()
    p = db.scalar(select(Perioada).where(Perioada.an_univ == an, Perioada.semestru == int(sem)))
    if p is None:
        print("perioada nu există", file=sys.stderr)
        return 1
    if args.preia:
        print("preluare:", preia_din_orar(db, p.id_perioada))
        db.commit()
    cfg = Config.din_dict(json.loads(args.config))
    inst = incarca_instanta(db, p.id_perioada, cfg)
    print(f"instanță: {len(inst.acts)} activități, {len(inst.atomi)} atomi, {len(inst.profesori)} profesori, "
          f"{len(inst.sali)} săli, {len(inst.pachete)} pachete, {len(inst.straturi)} straturi")
    reper = db.scalar(
        select(GenVarianta).where(GenVarianta.id_perioada == p.id_perioada, GenVarianta.sursa == "orar_actual")
    )
    if reper is not None:
        plasari, _ = citeste_varianta(db, reper.id)
        ev = evalueaza(inst, plasari)
        print(f"orarul actual: cost {ev.cost}, {len(ev.incalcari)} încălcări", {t: v for t, v in ev.termeni.items() if v})

    def progres(info: dict) -> None:
        print(f"  [{info['timp']:>6}s] {info['etapa']:<12} cost={info['cost']} margine={info['margine']}", flush=True)

    rez = genereaza(inst, timp=args.limita, fire=args.fire, saminta=args.saminta, progres=progres, lns=not args.fara_lns)
    print("stare:", rez.stare, "-", rez.mesaj)
    for c in rez.preverificari:
        print(f"  {c.nivel}: {c.mesaj}")
    for e in rez.etape:
        print("  etapă:", e)
    if rez.conflicte:
        print("  conflicte:", json.dumps(rez.conflicte, ensure_ascii=False, indent=1))
    if rez.evaluare:
        print(f"cost {rez.evaluare.cost}, {len(rez.evaluare.incalcari)} încălcări",
              {t: v for t, v in rez.evaluare.termeni.items() if v})
        for i in rez.evaluare.incalcari[:20]:
            print("   ", i.fel, i.mesaj)
    if args.salveaza and rez.plasari:
        v = salveaza_varianta(db, p.id_perioada, "Generat din linia de comandă", "generator", rez.plasari, rez.evaluare)
        db.commit()
        print("salvată varianta", v.id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
