"""Acțiunea „Schema”: structura bazei de date, generată din modele, și rândurile tabelelor."""
from __future__ import annotations

from datetime import date, datetime, time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Table, func, select
from sqlalchemy.orm import Session

from ..db.base import Base
from ..db.engine import get_db

router = APIRouter(tags=["admin: schema"])

#: Coloane care nu se arată niciodată în clar.
SENSIBILE = {
    ("USER", "PAROLA_HASH"),
    ("SSO_SESIUNE", "ID"),
    ("SSO_SESIUNE", "REFRESH_TOKEN"),
    ("SSO_SESIUNE", "ID_TOKEN"),
}


def _tabela(nume: str) -> Table:
    t = Base.metadata.tables.get(nume)
    if t is None:
        raise HTTPException(404, "tabela nu există")
    return t


def _unice(t: Table) -> set[str]:
    unice = {c.name for c in t.columns if c.unique}
    for c in t.constraints:
        cols = getattr(c, "columns", None)
        if c.__class__.__name__ == "UniqueConstraint" and cols is not None and len(cols) == 1:
            unice |= {col.name for col in cols}
    return unice


@router.get("/schema")
def schema(db: Session = Depends(get_db)) -> dict:
    tabele = []
    dialect = db.get_bind().dialect
    for t in Base.metadata.sorted_tables:
        unice = _unice(t)
        tabele.append(
            {
                "nume": t.name,
                "grup": t.info.get("grup", "altele"),
                "randuri": db.scalar(select(func.count()).select_from(t)) or 0,
                "coloane": [
                    {
                        "nume": c.name,
                        "tip": c.type.compile(dialect=dialect),
                        "pk": c.primary_key,
                        "nenul": not c.nullable,
                        "unic": c.name in unice,
                        "fk": [f"{fk.column.table.name}.{fk.column.name}" for fk in c.foreign_keys],
                        "sensibil": (t.name, c.name) in SENSIBILE,
                    }
                    for c in t.columns
                ],
                "unice_compuse": [
                    [col.name for col in c.columns]
                    for c in t.constraints
                    if c.__class__.__name__ == "UniqueConstraint" and len(c.columns) > 1
                ],
            }
        )
    return {"dialect": dialect.name, "tabele": tabele}


def _valoare(v: object) -> object:
    if isinstance(v, datetime | date | time):
        return v.isoformat()
    return v


@router.get("/schema/{tabela}/randuri")
def randuri(
    tabela: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    t = _tabela(tabela)
    ordine = list(t.primary_key.columns) or list(t.columns)[:1]
    total = db.scalar(select(func.count()).select_from(t)) or 0
    rows = db.execute(select(t).order_by(*ordine).limit(limit).offset(offset)).mappings().all()
    coloane = [c.name for c in t.columns]
    return {
        "tabela": t.name,
        "coloane": coloane,
        "total": total,
        "limit": limit,
        "offset": offset,
        "randuri": [
            [
                "••••" if (t.name, c) in SENSIBILE and r[c] is not None else _valoare(r[c])
                for c in coloane
            ]
            for r in rows
        ],
    }
