"""decizie pe materia aplicatiei

Revision ID: 090cb8fb5a74
Revises: d6552c82e6b1
Create Date: 2026-12-29 23:50:54.753698
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.sql.elements import conv


revision: str = '090cb8fb5a74'
down_revision: str | None = 'd6552c82e6b1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: numele final (fără convenția de denumire aplicată încă o dată)
CK = conv("ck_APLICATIE_MATERIE_decizie")


def upgrade() -> None:
    # acceptat / respins la o materie (#50); NULL = ca aplicația
    op.add_column('APLICATIE_MATERIE', sa.Column('DECIZIE', sa.String(length=10), nullable=True))
    op.create_check_constraint(CK, 'APLICATIE_MATERIE', """"DECIZIE" IN ('acceptat', 'respins')""")


def downgrade() -> None:
    op.drop_constraint(CK, 'APLICATIE_MATERIE', type_='check')
    op.drop_column('APLICATIE_MATERIE', 'DECIZIE')
