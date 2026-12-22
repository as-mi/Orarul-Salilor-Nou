"""culoarea proprie și repetarea anuală a unui eveniment

Revision ID: e85a1c6b4f70
Revises: d74f5b0a2e43
Create Date: 2026-12-22

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "e85a1c6b4f70"
down_revision = "d74f5b0a2e43"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("EVENIMENT", sa.Column("CULOARE", sa.String(length=7), nullable=True))
    op.add_column("EVENIMENT", sa.Column("REPETA_ANUAL", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_check_constraint(op.f("ck_EVENIMENT_culoare"), "EVENIMENT", "length(\"CULOARE\") = 7 AND \"CULOARE\" LIKE '#%'")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_EVENIMENT_culoare"), "EVENIMENT", type_="check")
    op.drop_column("EVENIMENT", "REPETA_ANUAL")
    op.drop_column("EVENIMENT", "CULOARE")
