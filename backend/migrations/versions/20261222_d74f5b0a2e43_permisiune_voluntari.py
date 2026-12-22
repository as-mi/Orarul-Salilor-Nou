"""permisiunea „voluntari” (panoul Voluntari)

Revision ID: d74f5b0a2e43
Revises: c63e4a9f1d32
Create Date: 2026-12-22

"""
from __future__ import annotations

from alembic import op

revision = "d74f5b0a2e43"
down_revision = "c63e4a9f1d32"
branch_labels = None
depends_on = None

VECHI = (
    "incarcare", "review", "editare", "orar_profesori", "sesizari", "evenimente", "statistici",
    "structura", "tutoriate", "utilizatori", "interfata",
)
NOI = (*VECHI, "voluntari")


def _constrangere(valori: tuple[str, ...]) -> None:
    lista = ", ".join(f"'{v}'" for v in valori)
    op.drop_constraint(op.f("ck_PERMISIUNE_cheie"), "PERMISIUNE", type_="check")
    op.create_check_constraint(op.f("ck_PERMISIUNE_cheie"), "PERMISIUNE", f'"CHEIE" IN ({lista})')


def upgrade() -> None:
    _constrangere(NOI)


def downgrade() -> None:
    op.execute("""DELETE FROM "PERMISIUNE" WHERE "CHEIE" = 'voluntari'""")
    _constrangere(VECHI)
