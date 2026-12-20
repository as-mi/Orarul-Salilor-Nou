"""link pe tema footerului

Revision ID: 7c3d9a1e4b52
Revises: 5b1f0c7e2a91
Create Date: 2026-12-20

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "7c3d9a1e4b52"
down_revision = "5b1f0c7e2a91"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("TEMA_INTERFATA", sa.Column("LINK", sa.String(length=300), nullable=True))


def downgrade() -> None:
    op.drop_column("TEMA_INTERFATA", "LINK")
