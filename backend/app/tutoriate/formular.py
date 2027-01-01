"""Form Builder: întrebările formularului de înscriere (#21).

Întrebările de sistem („La ce materie…”, disponibilitatea) nu sunt aici: le pune pagina de
înscriere din poziții și din grila de disponibilitate, deci nu se pot șterge din greșeală."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.engine import get_db
from ..db.models import AplicatieTutoriat, CampanieTutoriate, FormularIntrebare
from ..domain.tutoriate import formular_editabil
from . import schema as s
from .campanie import campania

router = APIRouter()

#: Întrebările cu care pornește formularul unei campanii noi (se pot edita sau șterge).
INTREBARI_IMPLICITE = (
    "Motivație: de ce vrei să fii tutore? Ce te-ar face un tutore bun pentru materiile alese?",
    "Recomandare: scrie-ne câteva cuvinte despre tine ca tutore (experiență, rezultate, cine te "
    "poate recomanda).",
)


def adauga_intrebari_implicite(db: Session, id_campanie: int) -> None:
    """Motivația și recomandarea, obligatorii, la începutul formularului (fără commit)."""
    for i, text in enumerate(INTREBARI_IMPLICITE, start=1):
        db.add(FormularIntrebare(id_campanie=id_campanie, ordine=i, tip="text", text=text, obligatorie=True))


def optiuni(q: FormularIntrebare) -> list[str]:
    try:
        lista = json.loads(q.optiuni or "[]")
    except ValueError:
        return []
    return [str(x) for x in lista] if isinstance(lista, list) else []


def descrie_intrebare(q: FormularIntrebare) -> s.Intrebare:
    return s.Intrebare(id=q.id_intrebare, ordine=q.ordine, tip=q.tip, text=q.text, obligatorie=q.obligatorie,
                       optiuni=optiuni(q))


def intrebari_campaniei(db: Session, id_campanie: int) -> list[FormularIntrebare]:
    return list(db.scalars(
        select(FormularIntrebare).where(FormularIntrebare.id_campanie == id_campanie)
        .order_by(FormularIntrebare.ordine, FormularIntrebare.id_intrebare)
    ))


def _raspuns(db: Session, c: CampanieTutoriate) -> s.Intrebari:
    nr = db.scalar(select(func.count()).select_from(AplicatieTutoriat).where(AplicatieTutoriat.id_campanie == c.id_campanie))
    return s.Intrebari(
        intrebari=[descrie_intrebare(q) for q in intrebari_campaniei(db, c.id_campanie)],
        editabil=formular_editabil(c.stare), nr_aplicatii=nr or 0,
    )


def _editabil(c: CampanieTutoriate) -> None:
    if not formular_editabil(c.stare):
        raise HTTPException(422, "formularul se poate edita doar în ciornă sau cât recrutarea e deschisă")


def _optiuni_valide(body: s.IntrebareNoua) -> list[str]:
    if body.tip == "text":
        return []
    curate = list(dict.fromkeys(o.strip()[:200] for o in body.optiuni if o.strip()))
    if not curate:
        raise HTTPException(422, "o întrebare cu alegere are nevoie de cel puțin o opțiune")
    return curate


def _intrebarea(db: Session, id_intrebare: int) -> tuple[FormularIntrebare, CampanieTutoriate]:
    q = db.get(FormularIntrebare, id_intrebare)
    if q is None:
        raise HTTPException(404, "întrebarea nu există")
    return q, db.get(CampanieTutoriate, q.id_campanie)


@router.get("/campanie/{id_campanie}/intrebari", response_model=s.Intrebari)
def intrebarile(id_campanie: int, db: Session = Depends(get_db)) -> s.Intrebari:
    return _raspuns(db, campania(db, id_campanie))


@router.post("/campanie/{id_campanie}/intrebari", response_model=s.Intrebari)
def intrebare_noua(id_campanie: int, body: s.IntrebareNoua, db: Session = Depends(get_db)) -> s.Intrebari:
    c = campania(db, id_campanie)
    _editabil(c)
    ultima = db.scalar(select(func.max(FormularIntrebare.ordine)).where(FormularIntrebare.id_campanie == c.id_campanie))
    db.add(FormularIntrebare(
        id_campanie=c.id_campanie, ordine=(ultima or 0) + 1, tip=body.tip, text=body.text.strip(),
        obligatorie=body.obligatorie, optiuni=json.dumps(_optiuni_valide(body), ensure_ascii=False),
    ))
    db.commit()
    return _raspuns(db, c)


@router.post("/campanie/{id_campanie}/intrebari/import", response_model=s.Intrebari)
def importa_formularul(id_campanie: int, body: s.ImportFormular, db: Session = Depends(get_db)) -> s.Intrebari:
    """„Importă formularul” (#55): înlocuiește întrebările campaniei cu copii ale întrebărilor unei
    campanii anterioare. Copiile sunt rânduri noi, deci se editează fără să schimbe sursa. Doar
    înainte de prima aplicație: altfel răspunsurile trimise ar rămâne fără întrebări."""
    c = campania(db, id_campanie)
    _editabil(c)
    if body.id_sursa == c.id_campanie:
        raise HTTPException(422, "alege o altă campanie din care să imporți formularul")
    sursa = campania(db, body.id_sursa)
    if _raspuns(db, c).nr_aplicatii:
        raise HTTPException(422, "formularul nu se mai importă după ce au fost trimise aplicații")
    for q in intrebari_campaniei(db, c.id_campanie):
        db.delete(q)
    db.flush()
    for i, q in enumerate(intrebari_campaniei(db, sursa.id_campanie), start=1):
        db.add(FormularIntrebare(
            id_campanie=c.id_campanie, ordine=i, tip=q.tip, text=q.text, obligatorie=q.obligatorie,
            optiuni=q.optiuni,
        ))
    db.commit()
    return _raspuns(db, c)


@router.put("/campanie/{id_campanie}/intrebari/ordine", response_model=s.Intrebari)
def reordoneaza(id_campanie: int, body: s.OrdineIntrebari, db: Session = Depends(get_db)) -> s.Intrebari:
    c = campania(db, id_campanie)
    _editabil(c)
    intrebari = {q.id_intrebare: q for q in intrebari_campaniei(db, c.id_campanie)}
    if sorted(body.ids) != sorted(intrebari):
        raise HTTPException(422, "ordinea trebuie să conțină exact întrebările formularului")
    for i, id_q in enumerate(body.ids, start=1):
        intrebari[id_q].ordine = i
    db.commit()
    return _raspuns(db, c)


@router.put("/intrebari/{id_intrebare}", response_model=s.Intrebari)
def modifica_intrebarea(id_intrebare: int, body: s.IntrebareNoua, db: Session = Depends(get_db)) -> s.Intrebari:
    q, c = _intrebarea(db, id_intrebare)
    _editabil(c)
    q.tip, q.text, q.obligatorie = body.tip, body.text.strip(), body.obligatorie
    q.optiuni = json.dumps(_optiuni_valide(body), ensure_ascii=False)
    db.commit()
    return _raspuns(db, c)


@router.delete("/intrebari/{id_intrebare}", response_model=s.Intrebari)
def sterge_intrebarea(id_intrebare: int, db: Session = Depends(get_db)) -> s.Intrebari:
    q, c = _intrebarea(db, id_intrebare)
    _editabil(c)
    db.delete(q)
    db.flush()
    for i, rest in enumerate(intrebari_campaniei(db, c.id_campanie), start=1):
        rest.ordine = i
    db.commit()
    return _raspuns(db, c)
