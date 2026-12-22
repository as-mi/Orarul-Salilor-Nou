"""tutoriate: contact, nota, orele de practică, prietenii și tipul sălii

Revision ID: b3d81f0c5a27
Revises: ea2f388c493f
Create Date: 2026-12-21 18:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'b3d81f0c5a27'
down_revision: str | None = 'ea2f388c493f'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIPURI = "'seminar', 'laborator'"


def upgrade() -> None:
    op.add_column('APLICATIE_TUTORIAT', sa.Column('TELEFON', sa.String(length=20), nullable=True))
    op.add_column('APLICATIE_TUTORIAT', sa.Column('EMAIL_CONTACT', sa.String(length=180), nullable=True))
    op.add_column('APLICATIE_TUTORIAT', sa.Column('ORE_PRACTICA', sa.Integer(), nullable=True))
    op.add_column('APLICATIE_TUTORIAT', sa.Column('PRIETENI', sa.Text(), server_default='[]', nullable=False))
    op.add_column('APLICATIE_MATERIE', sa.Column('NOTA_OBTINUTA', sa.Numeric(precision=4, scale=2), nullable=True))
    op.add_column('APLICATIE_MATERIE', sa.Column('TIP_SALA', sa.String(length=10), nullable=True))
    op.create_check_constraint(
        op.f('ck_APLICATIE_MATERIE_tip_sala'), 'APLICATIE_MATERIE', f'"TIP_SALA" IS NULL OR "TIP_SALA" IN ({TIPURI})',
    )
    op.add_column('TUTORIAT', sa.Column('TIP_SALA', sa.String(length=10), nullable=True))
    op.create_check_constraint(op.f('ck_TUTORIAT_tip_sala'), 'TUTORIAT', f'"TIP_SALA" IS NULL OR "TIP_SALA" IN ({TIPURI})')


def downgrade() -> None:
    op.drop_constraint(op.f('ck_TUTORIAT_tip_sala'), 'TUTORIAT', type_='check')
    op.drop_column('TUTORIAT', 'TIP_SALA')
    op.drop_constraint(op.f('ck_APLICATIE_MATERIE_tip_sala'), 'APLICATIE_MATERIE', type_='check')
    op.drop_column('APLICATIE_MATERIE', 'TIP_SALA')
    op.drop_column('APLICATIE_MATERIE', 'NOTA_OBTINUTA')
    op.drop_column('APLICATIE_TUTORIAT', 'PRIETENI')
    op.drop_column('APLICATIE_TUTORIAT', 'ORE_PRACTICA')
    op.drop_column('APLICATIE_TUTORIAT', 'EMAIL_CONTACT')
    op.drop_column('APLICATIE_TUTORIAT', 'TELEFON')
