"""publicul „departament” (dep) la evenimente și rezervări

Revision ID: b52d3f8e0c21
Revises: a41c2e7d9b10
Create Date: 2026-12-22

"""
from __future__ import annotations

from alembic import op

revision = "b52d3f8e0c21"
down_revision = "a41c2e7d9b10"
branch_labels = None
depends_on = None

VECHI = ("conectati", "studenti", "an", "terminal", "spec", "rol")
NOI = (*VECHI, "dep")
TABELE = ("EVENIMENT_PUBLIC", "REZERVARE_PUBLIC")


def _constrangeri(valori: tuple[str, ...]) -> None:
    lista = ", ".join(f"'{v}'" for v in valori)
    for t in TABELE:
        op.drop_constraint(op.f(f"ck_{t}_tip"), t, type_="check")
        op.create_check_constraint(op.f(f"ck_{t}_tip"), t, f'"TIP" IN ({lista})')


def upgrade() -> None:
    _constrangeri(NOI)


def downgrade() -> None:
    for t in TABELE:
        op.execute(f"""DELETE FROM "{t}" WHERE "TIP" = 'dep'""")
    _constrangeri(VECHI)
