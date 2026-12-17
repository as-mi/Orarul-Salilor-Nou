"""abonamente la Calendarul ASMI

Revision ID: ae6454b62d47
Revises: eac528358ca5
Create Date: 2026-12-16 20:30:51.074682
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op


revision: str = 'ae6454b62d47'
down_revision: str | None = 'eac528358ca5'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _contexte(valori: str) -> None:
    # autogenerate nu vede schimbarea unui CHECK
    op.drop_constraint(op.f('ck_ABONAMENT_CALENDAR_context'), 'ABONAMENT_CALENDAR', type_='check')
    op.create_check_constraint(op.f('ck_ABONAMENT_CALENDAR_context'), 'ABONAMENT_CALENDAR', f'"CONTEXT" IN ({valori})')


def upgrade() -> None:
    # contextul nou „asmi”: abonamentele la Calendarul ASMI (varianta în SLUG)
    _contexte("'grupa', 'sala', 'profesor', 'meu', 'asmi'")


def downgrade() -> None:
    op.execute('DELETE FROM "ABONAMENT_CALENDAR" WHERE "CONTEXT" = \'asmi\'')
    _contexte("'grupa', 'sala', 'profesor', 'meu'")
