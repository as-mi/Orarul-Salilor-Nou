"""citire web: citirile orarului de pe site-ul FMI și rândurile lor de verificat

Tabelele CITIRE_WEB și CITIRE_RAND, plus felul de sursă „web” în SURSA_ORAR.

Revision ID: c1a7e0b2d4f6
Revises: ea0ed9b1a7ae
Create Date: 2026-11-22 12:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'c1a7e0b2d4f6'
down_revision: str | None = 'ea0ed9b1a7ae'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('CITIRE_WEB',
    sa.Column('ID_CITIRE', sa.Integer(), nullable=False),
    sa.Column('AN_UNIV', sa.String(length=12), nullable=False),
    sa.Column('SEMESTRU', sa.Integer(), nullable=False),
    sa.Column('URL_GRUPE', sa.String(length=255), nullable=False),
    sa.Column('URL_PROFESORI', sa.String(length=255), nullable=False),
    sa.Column('STARE', sa.String(length=10), nullable=False),
    sa.Column('PROGRES', sa.String(length=200), nullable=True),
    sa.Column('EROARE', sa.Text(), nullable=True),
    sa.Column('RAPORT', sa.Text(), nullable=True),
    sa.Column('CREAT_LA', sa.DateTime(), nullable=False),
    sa.Column('TERMINAT_LA', sa.DateTime(), nullable=True),
    sa.Column('CREAT_DE', sa.String(length=120), nullable=True),
    sa.CheckConstraint('"STARE" IN (\'asteapta\', \'ruleaza\', \'gata\', \'esuat\')', name=op.f('ck_CITIRE_WEB_stare')),
    sa.PrimaryKeyConstraint('ID_CITIRE', name=op.f('pk_CITIRE_WEB')),
    info={'grup': 'citire'}
    )
    op.create_index(op.f('ix_CITIRE_WEB_STARE'), 'CITIRE_WEB', ['STARE'], unique=False)
    op.create_table('CITIRE_RAND',
    sa.Column('ID_RAND', sa.Integer(), nullable=False),
    sa.Column('ID_CITIRE', sa.Integer(), nullable=False),
    sa.Column('FORMATIUNE', sa.String(length=200), nullable=False),
    sa.Column('ZI', sa.String(length=12), nullable=False),
    sa.Column('ORE', sa.String(length=12), nullable=False),
    sa.Column('PROFESOR', sa.String(length=200), nullable=False),
    sa.Column('MATERIE', sa.String(length=200), nullable=False),
    sa.Column('TIP', sa.String(length=24), nullable=False),
    sa.Column('FRECVENTA', sa.String(length=12), nullable=False),
    sa.Column('SAPTAMANI', sa.String(length=80), nullable=False),
    sa.Column('SEMIGRUPA', sa.String(length=12), nullable=False),
    sa.Column('SALA', sa.String(length=80), nullable=False),
    sa.Column('INCREDERE', sa.Float(), nullable=False),
    sa.Column('NESIGURE', sa.String(length=120), nullable=False),
    sa.Column('BBOX', sa.String(length=40), nullable=False),
    sa.Column('PAGINA', sa.String(length=80), nullable=False),
    sa.Column('CONFIRMAT', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('OMIS', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.ForeignKeyConstraint(['ID_CITIRE'], ['CITIRE_WEB.ID_CITIRE'], name=op.f('fk_CITIRE_RAND_ID_CITIRE_CITIRE_WEB'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ID_RAND', name=op.f('pk_CITIRE_RAND')),
    info={'grup': 'citire'}
    )
    op.create_index(op.f('ix_CITIRE_RAND_ID_CITIRE'), 'CITIRE_RAND', ['ID_CITIRE'], unique=False)
    op.drop_constraint(op.f('ck_SURSA_ORAR_fel'), 'SURSA_ORAR', type_='check')
    op.create_check_constraint(op.f('ck_SURSA_ORAR_fel'), 'SURSA_ORAR', '"FEL" IN (\'csv\', \'web\')')


def downgrade() -> None:
    op.execute('DELETE FROM "SURSA_ORAR" WHERE "FEL" = \'web\'')
    op.drop_constraint(op.f('ck_SURSA_ORAR_fel'), 'SURSA_ORAR', type_='check')
    op.create_check_constraint(op.f('ck_SURSA_ORAR_fel'), 'SURSA_ORAR', '"FEL" IN (\'csv\')')
    op.drop_index(op.f('ix_CITIRE_RAND_ID_CITIRE'), table_name='CITIRE_RAND')
    op.drop_table('CITIRE_RAND')
    op.drop_index(op.f('ix_CITIRE_WEB_STARE'), table_name='CITIRE_WEB')
    op.drop_table('CITIRE_WEB')
