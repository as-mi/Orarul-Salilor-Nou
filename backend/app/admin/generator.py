"""Acțiunea „Generator de orare”: datele generatorului (cerințe, săli, grupe, pachete,
disponibilitate), rulările din coadă, variantele (vizualizare, editare manuală, blocări) și
publicarea unei variante în orarul public."""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.interogari import perioade_cu_ore
from ..db.models import (
    Activitate, ActivitateGrupa, ActivitateProfesor, CerintaCoprofesor, CerintaPlan, CerintaProfesor, Disponibilitate, DisponibilitateStare, GenPlasare,
    GenRulare, GenVarianta, Grupa, Materie, PachetConfig, Perioada, Profesor, Sala,
)
from ..db.vocabular import (
    CATEGORII_SALA, FELURI_PROFESOR, FELURI_RULARE, ORA_MAX, ORA_MIN, STARI_DISPONIBILITATE, TIPARE,
)
from ..domain.coprofesori import text_saptamani
from ..generator.date import (
    Ierarhie, categorie_sala, citeste_varianta, incarca_instanta, preia_din_orar, publica, raport_json,
)
from ..generator.disponibilitate_csv import marcheaza
from ..generator.instanta import FAMILII, PONDERI_IMPLICITE, ZILE, Config, Plasare
from ..generator.preverificari import preverifica
from ..generator.verificare import ETICHETE_TERMENI, evalueaza
from .deps import cere_admin

router = APIRouter(prefix="/generator", tags=["admin: generator"])


class CoprofesorIn(BaseModel):
    """Un profesor în plus: cu săptămâni predă doar atunci (titularul restul), fără predă
    împreună cu titularul."""

    id_profesor: int
    saptamani: str | None = Field(default=None, max_length=80)


def valideaza_coprofesori(db: Session, lista: list[CoprofesorIn], titular: int | None) -> list[tuple[int, str | None]]:
    if lista and titular is None:
        raise HTTPException(422, "alege întâi titularul; ceilalți profesori se adaugă lângă el")
    rez: list[tuple[int, str | None]] = []
    for c in lista:
        if c.id_profesor == titular or any(c.id_profesor == x for x, _s in rez):
            raise HTTPException(422, "un profesor apare de două ori")
        if db.get(Profesor, c.id_profesor) is None:
            raise HTTPException(422, "profesorul nu există")
        try:
            rez.append((c.id_profesor, text_saptamani(c.saptamani)))
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
    return rez


def coprofesori_json(db: Session, model, coloana, ids: list[int]) -> dict[int, list[dict]]:  # noqa: ANN001
    """{id → [{id_profesor, nume, saptamani}]} dintr-un tabel *_PROFESOR / CERINTA_COPROFESOR."""
    rez: dict[int, list[dict]] = {}
    for x, nume in db.execute(
        select(model, Profesor.nume)
        .join(Profesor, Profesor.id_profesor == model.id_profesor)
        .where(coloana.in_(ids or [-1]))
        .order_by(model.saptamani, Profesor.nume)
    ).all():
        rez.setdefault(getattr(x, coloana.key), []).append(
            {"id_profesor": x.id_profesor, "nume": nume, "saptamani": x.saptamani}
        )
    return rez


def _perioada(db: Session, pid: int) -> Perioada:
    p = db.get(Perioada, pid)
    if p is None:
        raise HTTPException(404, "perioada nu există")
    return p


def _acum() -> datetime:
    return datetime.now().replace(microsecond=0)


def _json(s: str | None) -> dict | None:
    return json.loads(s) if s else None


# ---------------------------------------------------------------- general


@router.get("/vocabular")
def vocabular() -> dict:
    return {
        "categorii": CATEGORII_SALA,
        "tipare": TIPARE,
        "feluri_profesor": FELURI_PROFESOR,
        "familii": FAMILII,
        "ponderi": PONDERI_IMPLICITE,
        "termeni": ETICHETE_TERMENI,
        "zile": list(ZILE),
        "ore": list(range(ORA_MIN, ORA_MAX)),
        "implicit": Config().ca_dict(),
    }


@router.get("/perioade")
def perioade(db: Session = Depends(get_db)) -> list[dict]:
    cerinte = dict(
        db.execute(select(Activitate.id_perioada, func.count()).group_by(Activitate.id_perioada)).all()
    )
    return [
        {
            "id": p.id_perioada, "an": p.an_univ, "semestru": p.semestru, "implicita": p.implicita,
            "ore": n, "cerinte": cerinte.get(p.id_perioada, 0),
        }
        for p, n in perioade_cu_ore(db)
    ]


@router.get("/{pid}/stare")
def stare(pid: int, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    inst = incarca_instanta(db, pid)
    return {
        "cerinte": len(inst.acts),
        "atomi": len(inst.atomi),
        "profesori": len(inst.profesori),
        "sali": len(inst.sali),
        "pachete": len(inst.pachete),
        "straturi": [{"paritate": s.paritate, "saptamani": sorted(s.saptamani)} for s in inst.straturi],
        "preverificari": [c.ca_dict() for c in preverifica(inst)] if inst.acts else [],
    }


@router.post("/{pid}/preia")
def preia(pid: int, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    rez = preia_din_orar(db, pid)
    db.commit()
    return rez


# ---------------------------------------------------------------- cerințe


@router.get("/{pid}/cerinte")
def cerinte(pid: int, db: Session = Depends(get_db)) -> list[dict]:
    p = _perioada(db, pid)
    noduri = {g.id_grupa: g for g in db.scalars(select(Grupa).where(Grupa.an_universitar == p.an_univ))}
    materii = {m.id_materie: m.nume for m in db.scalars(select(Materie))}
    profi = {x.id_profesor: x.nume for x in db.scalars(select(Profesor))}
    sali = {s.id_sala: s.nume for s in db.scalars(select(Sala))}
    acts = list(db.scalars(select(Activitate).where(Activitate.id_perioada == pid).order_by(Activitate.id_activitate)))
    legate: dict[int, list[str]] = {}
    for ag in db.scalars(
        select(ActivitateGrupa).where(ActivitateGrupa.id_activitate.in_([a.id_activitate for a in acts] or [-1]))
    ):
        if ag.id_grupa in noduri:
            legate.setdefault(ag.id_activitate, []).append(noduri[ag.id_grupa].nume)
    coprofi = coprofesori_json(db, ActivitateProfesor, ActivitateProfesor.id_activitate, [a.id_activitate for a in acts])
    return [
        {
            "id": a.id_activitate,
            "materie": materii.get(a.id_materie, "?"),
            "tip": a.tip or "",
            "durata": a.durata,
            "tipar": a.tipar,
            "saptamani": a.saptamani,
            "formatiune": noduri[a.id_grupa].nume if a.id_grupa in noduri else "?",
            "pachet": a.id_grupa in noduri and noduri[a.id_grupa].tip == "optional",
            "semigrupa": a.semigrupa,
            "legate": sorted(legate.get(a.id_activitate, [])),
            "id_profesor": a.id_profesor,
            "profesor": profi.get(a.id_profesor),
            "coprofesori": coprofi.get(a.id_activitate, []),
            "categorie_sala": a.categorie_sala,
            "id_sala_fixa": a.id_sala_fixa,
            "sala_fixa": sali.get(a.id_sala_fixa),
            "nr_studenti": a.nr_studenti,
            "id_cerinta": a.id_cerinta,
            "profesor_fixat": a.profesor_fixat,
        }
        for a in acts
    ]


class CerintaIn(BaseModel):
    durata: int | None = Field(default=None, ge=1, le=6)
    tipar: str | None = None
    saptamani: str | None = Field(default=None, max_length=80)
    id_profesor: int | None = None
    categorie_sala: str | None = None
    id_sala_fixa: int | None = None
    nr_studenti: int | None = Field(default=None, ge=1, le=2000)
    profesor_fixat: bool | None = None
    #: None = neschimbați; [] = doar titularul
    coprofesori: list[CoprofesorIn] | None = None


@router.put("/cerinte/{aid}")
def modifica_cerinta(aid: int, body: CerintaIn, db: Session = Depends(get_db)) -> dict:
    a = db.get(Activitate, aid)
    if a is None:
        raise HTTPException(404, "cerința nu există")
    date = body.model_dump(exclude_unset=True)
    if "durata" in date and date["durata"] is None:
        raise HTTPException(422, "durata e obligatorie")
    if "tipar" in date and date["tipar"] not in TIPARE:
        raise HTTPException(422, f"tiparul trebuie să fie unul din {', '.join(TIPARE)}")
    if "categorie_sala" in date and date["categorie_sala"] not in (None, *CATEGORII_SALA):
        raise HTTPException(422, "categorie de sală necunoscută")
    if date.get("id_profesor") is not None and db.get(Profesor, date["id_profesor"]) is None:
        raise HTTPException(422, "profesorul nu există")
    if date.get("id_sala_fixa") is not None and db.get(Sala, date["id_sala_fixa"]) is None:
        raise HTTPException(422, "sala nu există")
    if "saptamani" in date:
        date["saptamani"] = (date["saptamani"] or "").strip() or None
    if date.get("profesor_fixat") is None:
        date.pop("profesor_fixat", None)
        # profesorul ales de mână la o activitate din plan nu mai e schimbat de repartizare
        if "id_profesor" in date and a.id_cerinta is not None and date["id_profesor"] != a.id_profesor:
            date["profesor_fixat"] = date["id_profesor"] is not None
    lista = date.pop("coprofesori", None)
    for k, v in date.items():
        setattr(a, k, v)
    if lista is not None or "id_profesor" in date:
        if lista is None:  # titular nou: ceilalți rămân, mai puțin el însuși
            body.coprofesori = [
                CoprofesorIn(id_profesor=x.id_profesor, saptamani=x.saptamani)
                for x in db.scalars(select(ActivitateProfesor).where(ActivitateProfesor.id_activitate == aid))
                if x.id_profesor != a.id_profesor and a.id_profesor is not None
            ]
        noi = valideaza_coprofesori(db, body.coprofesori or [], a.id_profesor)
        db.execute(delete(ActivitateProfesor).where(ActivitateProfesor.id_activitate == aid))
        db.add_all(ActivitateProfesor(id_activitate=aid, id_profesor=x, saptamani=sapt) for x, sapt in noi)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- resurse


@router.get("/{pid}/resurse")
def resurse(pid: int, db: Session = Depends(get_db)) -> dict:
    p = _perioada(db, pid)
    ier = Ierarhie.a_anului(db, p.an_univ)
    acts = list(db.scalars(select(Activitate).where(Activitate.id_perioada == pid)))
    ore_prof: dict[int, int] = {}
    for a in acts:
        if a.id_profesor:
            ore_prof[a.id_profesor] = ore_prof.get(a.id_profesor, 0) + a.durata
    durate = {a.id_activitate: a.durata for a in acts}
    for x in db.scalars(select(ActivitateProfesor).where(ActivitateProfesor.id_activitate.in_(list(durate) or [-1]))):
        ore_prof[x.id_profesor] = ore_prof.get(x.id_profesor, 0) + durate[x.id_activitate]
    cu_disp = set(
        db.scalars(select(Disponibilitate.id_profesor).where(Disponibilitate.id_perioada == pid).distinct())
    ) | set(db.scalars(select(DisponibilitateStare.id_profesor).where(DisponibilitateStare.id_perioada == pid)))
    # și profesorii din echipele planului, încă fără activități
    linii = select(CerintaPlan.id).where(CerintaPlan.id_perioada == pid)
    for x in db.scalars(select(CerintaProfesor.id_profesor).where(CerintaProfesor.id_cerinta.in_(linii))):
        ore_prof.setdefault(x, 0)
    for x in db.scalars(select(CerintaPlan.id_profesor).where(CerintaPlan.id_perioada == pid)):
        if x is not None:
            ore_prof.setdefault(x, 0)
    for x in db.scalars(select(CerintaCoprofesor.id_profesor).where(CerintaCoprofesor.id_cerinta.in_(linii))):
        ore_prof.setdefault(x, 0)
    frunze: set[int] = set()
    for g in ier.noduri.values():
        if g.tip != "optional" and g.parinte is None:
            frunze |= ier.frunze(g.id_grupa)
    alegeri = {c.id_grupa: c.alegeri for c in db.scalars(select(PachetConfig))}

    def parinte(i: int) -> str | None:
        par = ier.noduri[i].parinte
        return ier.noduri[par].nume if par in ier.noduri else None

    return {
        "sali": [
            {
                "id": s.id_sala, "nume": s.nume, "tip": s.tip, "categorie": categorie_sala(s),
                "categorie_setata": s.categorie, "nr_locuri": s.nr_locuri, "corp": s.corp, "blocata": s.blocata,
            }
            for s in db.scalars(select(Sala).order_by(Sala.nume))
        ],
        "grupe": sorted(
            (
                {"id": i, "nume": ier.noduri[i].nume, "tip": ier.noduri[i].tip,
                 "nr_studenti": ier.noduri[i].nr_studenti, "parinte": parinte(i)}
                for i in frunze
            ),
            key=lambda g: g["nume"],
        ),
        "formatiuni": sorted(
            ({"id": g.id_grupa, "nume": g.nume, "tip": g.tip} for g in ier.noduri.values()),
            key=lambda g: (g["tip"], g["nume"]),
        ),
        "pachete": sorted(
            (
                {"id": g.id_grupa, "nume": g.nume, "alegeri": alegeri.get(g.id_grupa, 1)}
                for g in ier.noduri.values()
                if g.tip == "optional"
            ),
            key=lambda g: g["nume"],
        ),
        "profesori": [
            {
                "id": x.id_profesor, "nume": x.nume, "fel": x.fel, "ore": ore_prof.get(x.id_profesor, 0),
                "disponibilitate": x.id_profesor in cu_disp, "cont": x.id_user is not None,
            }
            for x in db.scalars(
                select(Profesor).where(Profesor.id_profesor.in_(list(ore_prof) or [-1])).order_by(Profesor.nume)
            )
        ],
    }


class SalaIn(BaseModel):
    categorie: str | None = None
    nr_locuri: int | None = Field(default=None, ge=1, le=2000)
    corp: str | None = Field(default=None, max_length=40)


@router.put("/sali/{sid}")
def modifica_sala(sid: int, body: SalaIn, db: Session = Depends(get_db)) -> dict:
    s = db.get(Sala, sid)
    if s is None:
        raise HTTPException(404, "sala nu există")
    date = body.model_dump(exclude_unset=True)
    if date.get("categorie") not in (None, *CATEGORII_SALA):
        raise HTTPException(422, "categorie necunoscută")
    if "corp" in date:
        date["corp"] = (date["corp"] or "").strip() or None
    for k, v in date.items():
        setattr(s, k, v)
    db.commit()
    return {"ok": True}


class StudentiIn(BaseModel):
    nr_studenti: int | None = Field(default=None, ge=1, le=2000)


@router.put("/grupe/{gid}")
def modifica_grupa(gid: int, body: StudentiIn, db: Session = Depends(get_db)) -> dict:
    g = db.get(Grupa, gid)
    if g is None:
        raise HTTPException(404, "grupa nu există")
    g.nr_studenti = body.nr_studenti
    db.commit()
    return {"ok": True}


class StudentiInMasa(BaseModel):
    grupa: int | None = Field(default=None, ge=1, le=2000)
    semigrupa: int | None = Field(default=None, ge=1, le=2000)
    doar_goale: bool = True


@router.post("/{pid}/grupe/studenti")
def studenti_in_masa(pid: int, body: StudentiInMasa, db: Session = Depends(get_db)) -> dict:
    """Numărul de studenți pe toate frunzele anului (grupe fără semigrupe / semigrupe)."""
    p = _perioada(db, pid)
    ier = Ierarhie.a_anului(db, p.an_univ)
    n = 0
    for g in ier.noduri.values():
        if g.tip == "optional" or ier.frunze(g.id_grupa) != {g.id_grupa}:
            continue
        val = body.semigrupa if g.tip == "semigrupa" else body.grupa
        if val is None or (body.doar_goale and g.nr_studenti):
            continue
        g.nr_studenti = val
        n += 1
    db.commit()
    return {"actualizate": n}


class PachetIn(BaseModel):
    alegeri: int = Field(ge=1, le=20)


@router.put("/pachete/{gid}")
def modifica_pachet(gid: int, body: PachetIn, db: Session = Depends(get_db)) -> dict:
    g = db.get(Grupa, gid)
    if g is None or g.tip != "optional":
        raise HTTPException(404, "pachetul nu există")
    c = db.get(PachetConfig, gid) or PachetConfig(id_grupa=gid)
    c.alegeri = body.alegeri
    db.add(c)
    db.commit()
    return {"ok": True}


class ProfesorIn(BaseModel):
    fel: str


@router.put("/profesori/{prid}")
def modifica_profesor(prid: int, body: ProfesorIn, db: Session = Depends(get_db)) -> dict:
    x = db.get(Profesor, prid)
    if x is None:
        raise HTTPException(404, "profesorul nu există")
    if body.fel not in FELURI_PROFESOR:
        raise HTTPException(422, "fel necunoscut")
    x.fel = body.fel
    db.commit()
    return {"ok": True}


class OraDisp(BaseModel):
    zi: str
    ora: int
    stare: str


class DisponibilitateIn(BaseModel):
    ore: list[OraDisp]


@router.get("/{pid}/disponibilitate/{prid}")
def disponibilitate(pid: int, prid: int, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    rows = db.scalars(
        select(Disponibilitate).where(Disponibilitate.id_perioada == pid, Disponibilitate.id_profesor == prid)
    )
    return {"ore": [{"zi": d.zi, "ora": d.ora, "stare": d.stare} for d in rows]}


@router.put("/{pid}/disponibilitate/{prid}")
def salveaza_disponibilitate(pid: int, prid: int, body: DisponibilitateIn, db: Session = Depends(get_db)) -> dict:
    _perioada(db, pid)
    if db.get(Profesor, prid) is None:
        raise HTTPException(404, "profesorul nu există")
    vazute: dict[tuple[str, int], str] = {}
    for o in body.ore:
        if o.zi not in ZILE or not ORA_MIN <= o.ora < ORA_MAX or o.stare not in STARI_DISPONIBILITATE:
            raise HTTPException(422, f"oră invalidă: {o.zi} {o.ora} {o.stare}")
        vazute[(o.zi, o.ora)] = o.stare
    db.execute(
        delete(Disponibilitate).where(Disponibilitate.id_perioada == pid, Disponibilitate.id_profesor == prid)
    )
    db.add_all(
        Disponibilitate(id_profesor=prid, id_perioada=pid, zi=zi, ora=ora, stare=st)
        for (zi, ora), st in sorted(vazute.items())
    )
    marcheaza(db, prid, pid, "admin")
    db.commit()
    return {"ore": len(vazute)}


# ---------------------------------------------------------------- rulări


class RulareIn(BaseModel):
    fel: str = "generare"
    id_varianta_baza: int | None = None
    config: dict = Field(default_factory=dict)


def _rulare(r: GenRulare, complet: bool = False) -> dict:
    progres = _json(r.progres) or {}
    rezultat = _json(r.rezultat) or {}
    d = {
        "id": r.id,
        "fel": r.fel,
        "stare": r.stare,
        "creata_la": r.creata_la.isoformat(),
        "pornita_la": r.pornita_la.isoformat() if r.pornita_la else None,
        "terminata_la": r.terminata_la.isoformat() if r.terminata_la else None,
        "creata_de": r.creata_de,
        "anulare": r.anulare,
        "id_varianta_baza": r.id_varianta_baza,
        "id_varianta_rezultat": r.id_varianta_rezultat,
        "etapa": progres.get("etapa"),
        "timp": progres.get("timp"),
        "cost": rezultat.get("cost", progres.get("cost")),
        "mesaj": rezultat.get("mesaj"),
        "limita": (_json(r.config) or {}).get("timp"),
    }
    if complet:
        d["config"] = _json(r.config)
        d["progres"] = progres
        d["rezultat"] = rezultat
    return d


@router.post("/{pid}/rulari")
def porneste(pid: int, body: RulareIn, db: Session = Depends(get_db), user: dict = Depends(cere_admin)) -> dict:
    _perioada(db, pid)
    if body.fel not in FELURI_RULARE:
        raise HTTPException(422, "fel de rulare necunoscut")
    if not db.scalar(select(func.count()).select_from(Activitate).where(Activitate.id_perioada == pid)):
        raise HTTPException(409, "nu există cerințe: preia-le din orarul actual sau desfă planul (tabul Plan)")
    asteapta = db.scalar(
        select(func.count())
        .select_from(Activitate)
        .join(CerintaPlan, CerintaPlan.id == Activitate.id_cerinta)
        .where(
            Activitate.id_perioada == pid,
            Activitate.id_profesor.is_(None),
            CerintaPlan.id_profesor.is_(None),
            CerintaPlan.id.in_(select(CerintaProfesor.id_cerinta)),
        )
    )
    if asteapta:
        raise HTTPException(409, f"{asteapta} activități din plan n-au profesor: repartizează întâi profesorii (tabul Plan)")
    if body.fel == "reoptimizare" and body.id_varianta_baza is None:
        raise HTTPException(422, "re-optimizarea pornește dintr-o variantă")
    if body.id_varianta_baza is not None:
        v = db.get(GenVarianta, body.id_varianta_baza)
        if v is None or v.id_perioada != pid:
            raise HTTPException(404, "varianta nu există")
    cfg = dict(body.config)
    cfg["timp"] = max(10, min(3600, int(cfg.get("timp", 300))))
    r = GenRulare(
        id_perioada=pid, fel=body.fel, stare="in_asteptare", config=json.dumps(cfg, ensure_ascii=False),
        id_varianta_baza=body.id_varianta_baza, creata_de=(user.get("nume") or "")[:120] or None,
        creata_la=_acum(),
    )
    db.add(r)
    db.commit()
    return _rulare(r)


@router.get("/{pid}/rulari")
def rulari(pid: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(GenRulare).where(GenRulare.id_perioada == pid).order_by(GenRulare.id.desc()).limit(50))
    return [_rulare(r) for r in rows]


@router.get("/rulari/{rid}")
def rulare(rid: int, db: Session = Depends(get_db)) -> dict:
    r = db.get(GenRulare, rid)
    if r is None:
        raise HTTPException(404, "rularea nu există")
    return _rulare(r, complet=True)


@router.post("/rulari/{rid}/anuleaza")
def anuleaza(rid: int, db: Session = Depends(get_db)) -> dict:
    r = db.get(GenRulare, rid)
    if r is None:
        raise HTTPException(404, "rularea nu există")
    if r.stare == "in_asteptare":
        r.stare, r.terminata_la = "anulata", _acum()
    elif r.stare == "ruleaza":
        r.anulare = True
    db.commit()
    return _rulare(r)


# ---------------------------------------------------------------- variante


def _varianta(v: GenVarianta) -> dict:
    raport = _json(v.raport) or {}
    return {
        "id": v.id,
        "nume": v.nume,
        "sursa": v.sursa,
        "creata_la": v.creata_la.isoformat(),
        "cost": v.cost,
        "valida": raport.get("valida"),
        "incalcari": sum(x["numar"] for x in raport.get("incalcari_pe_fel", [])),
        "publicata_la": v.publicata_la.isoformat() if v.publicata_la else None,
    }


@router.get("/{pid}/variante")
def variante(pid: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(GenVarianta).where(GenVarianta.id_perioada == pid).order_by(GenVarianta.id.desc()))
    return [_varianta(v) for v in rows]


def _get_varianta(db: Session, vid: int) -> GenVarianta:
    v = db.get(GenVarianta, vid)
    if v is None:
        raise HTTPException(404, "varianta nu există")
    return v


@router.get("/variante/{vid}")
def varianta(vid: int, db: Session = Depends(get_db)) -> dict:
    v = _get_varianta(db, vid)
    inst = incarca_instanta(db, v.id_perioada)
    p = _perioada(db, v.id_perioada)
    ier = Ierarhie.a_anului(db, p.an_univ)
    sali = {s.id_sala: s.nume for s in db.scalars(select(Sala))}
    plasari = []
    for r in db.scalars(select(GenPlasare).where(GenPlasare.id_varianta == vid)):
        a = inst.acts.get(r.id_activitate)
        if a is None:
            continue
        # cine vede activitatea: obligatoriile, cursurile de pachet și instanțele pachetului
        atomi = inst.atomi_ocupati(a) or (inst.pachete[a.pachet].tinte if a.pachet is not None else frozenset())
        plasari.append({
            "id": a.id,
            "zi": r.zi,
            "ora": r.ora,
            "durata": a.durata,
            "paritate": r.paritate,
            "bisapt": a.bisapt,
            "id_sala": r.id_sala,
            "sala": sali.get(r.id_sala) if r.id_sala else None,
            "blocat_timp": r.blocat_timp,
            "blocat_sala": r.blocat_sala,
            "materie": a.materie,
            "tip": a.tip,
            "eticheta": a.eticheta,
            "pachet": a.pachet is not None,
            "id_profesor": a.profesor,
            "profesor": inst.nume_profi(a) if a.ids_profi else None,
            "ids_profesori": list(a.ids_profi),
            "categorie": inst.categorie_efectiva(a),
            "sali_eligibile": [s.id for s in inst.sali_eligibile(a)],
            "atomi": sorted(atomi),
        })

    def grupa_atom(x: int) -> str:
        g = ier.noduri[x]
        return ier.noduri[g.parinte].nume if g.tip == "semigrupa" and g.parinte in ier.noduri else g.nume

    return {
        **_varianta(v),
        "raport": _json(v.raport),
        "plasari": plasari,
        "atomi": [
            {"id": x, "nume": ier.noduri[x].nume, "grupa": grupa_atom(x)}
            for x in sorted((i for i in inst.atomi if i in ier.noduri), key=lambda i: ier.noduri[i].nume)
        ],
        "profesori": sorted(({"id": x.id, "nume": x.nume} for x in inst.profesori.values()), key=lambda x: x["nume"]),
        "sali": sorted(
            ({"id": s.id, "nume": s.nume, "categorie": s.categorie} for s in inst.sali.values()), key=lambda s: s["nume"]
        ),
    }


@router.delete("/variante/{vid}")
def sterge_varianta(vid: int, db: Session = Depends(get_db)) -> dict:
    v = _get_varianta(db, vid)
    db.execute(delete(GenPlasare).where(GenPlasare.id_varianta == vid))
    db.delete(v)
    db.commit()
    return {"ok": True}


class PlasareIn(BaseModel):
    zi: str
    ora: int
    paritate: str | None = None
    id_sala: int | None = None
    blocat_timp: bool = False
    blocat_sala: bool = False
    doar_verifica: bool = False


def _rezumat(ev) -> dict:  # noqa: ANN001
    return {"cost": ev.cost, "incalcari": len(ev.incalcari), "valida": ev.valida}


@router.put("/variante/{vid}/plasari/{aid}")
def muta(vid: int, aid: int, body: PlasareIn, db: Session = Depends(get_db)) -> dict:
    """Mută o activitate (sau doar îi schimbă blocările). Răspunde cu efectul: costul și
    încălcările înainte și după; cu `doar_verifica` nu salvează nimic."""
    v = _get_varianta(db, vid)
    r = db.get(GenPlasare, (vid, aid))
    if r is None:
        raise HTTPException(404, "activitatea nu e în variantă")
    if body.zi not in ZILE or not ORA_MIN <= body.ora < ORA_MAX:
        raise HTTPException(422, "zi sau oră în afara grilei")
    if body.paritate not in (None, "SI", "SP"):
        raise HTTPException(422, "paritatea e SI, SP sau nimic")
    inst = incarca_instanta(db, v.id_perioada)
    plasari, _ = citeste_varianta(db, vid)
    ev_inainte = evalueaza(inst, plasari)
    nou = dict(plasari)
    nou[aid] = Plasare(ZILE.index(body.zi), body.ora, body.paritate, body.id_sala)
    ev_dupa = evalueaza(inst, nou)
    vechi = {(i.fel, i.mesaj) for i in ev_inainte.incalcari}
    dupa = {(i.fel, i.mesaj) for i in ev_dupa.incalcari}
    noi = [{"fel": f, "mesaj": m} for f, m in sorted(dupa - vechi)]
    if not body.doar_verifica:
        r.zi, r.ora, r.paritate, r.id_sala = body.zi, body.ora, body.paritate, body.id_sala
        r.blocat_timp, r.blocat_sala = body.blocat_timp, body.blocat_sala
        extra = {k: x for k, x in (_json(v.raport) or {}).items() if k in ("stare_generare", "config")}
        v.cost = ev_dupa.cost
        v.raport = raport_json(ev_dupa, extra)
        if v.sursa == "generator" and nou[aid] != plasari.get(aid):
            v.sursa = "manual"
        db.commit()
    return {
        "inainte": _rezumat(ev_inainte),
        "dupa": _rezumat(ev_dupa),
        "noi": noi[:30],
        "rezolvate": len(vechi - dupa),
        "termeni": {k: ev_dupa.termeni.get(k, 0) - ev_inainte.termeni.get(k, 0) for k in ev_dupa.termeni},
        "salvat": not body.doar_verifica,
    }


@router.post("/variante/{vid}/publica")
def publica_varianta(vid: int, db: Session = Depends(get_db)) -> dict:
    v = _get_varianta(db, vid)
    try:
        rez = publica(db, v)
    except ValueError as e:
        db.rollback()
        raise HTTPException(409, str(e)) from e
    db.commit()
    return rez
