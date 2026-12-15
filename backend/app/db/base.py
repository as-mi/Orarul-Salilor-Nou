"""Baza declarativă comună. Numele constrângerilor sunt deterministe, ca migrările Alembic să
le poată referi pe nume și pe Postgres, și pe SQLite (teste)."""
from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import CheckConstraint, MetaData
from sqlalchemy.orm import DeclarativeBase

CONVENTIE = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTIE)


def check_in(coloana: str, valori: Iterable[object], nume: str, *, nullable: bool = False) -> CheckConstraint:
    """CHECK "COLOANA" IN (...), cu valorile din vocabular. Coloanele sunt cu majuscule, deci
    trebuie citate și în Postgres."""
    lista = ", ".join(f"'{v}'" if isinstance(v, str) else str(v) for v in valori)
    expr = f'"{coloana}" IN ({lista})'
    if nullable:
        expr = f'"{coloana}" IS NULL OR {expr}'
    return CheckConstraint(expr, name=nume)
