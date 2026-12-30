"""termenul aplicatiilor

Revision ID: 6713a51d1aa8
Revises: 090cb8fb5a74
Create Date: 2026-12-30 00:00:05.012409
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '6713a51d1aa8'
down_revision: str | None = '090cb8fb5a74'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # termenul-limită al aplicațiilor (#45), în UTC
    op.add_column('CAMPANIE_TUTORIATE', sa.Column('TERMEN_APLICARE', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('CAMPANIE_TUTORIATE', 'TERMEN_APLICARE')
