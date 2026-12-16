"""calendar: publicul studenți pe specializări, locul online/extern cu link, linkul evenimentului

Revision ID: eac528358ca5
Revises: 2fb11195d39e
Create Date: 2026-12-16 19:39:34.043430
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'eac528358ca5'
down_revision: str | None = '2fb11195d39e'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


VECHI = "'conectati', 'an', 'terminal', 'rol'"
NOI = "'conectati', 'studenti', 'an', 'terminal', 'spec', 'rol'"


def _tipuri(valori: str) -> None:
    # autogenerate nu vede schimbarea unui CHECK
    for tabel in ("EVENIMENT_PUBLIC", "REZERVARE_PUBLIC"):
        op.drop_constraint(op.f(f"ck_{tabel}_tip"), tabel, type_="check")
        op.create_check_constraint(op.f(f"ck_{tabel}_tip"), tabel, f'"TIP" IN ({valori})')


def upgrade() -> None:
    op.add_column('EVENIMENT', sa.Column('TIP_LOC', sa.String(length=8), nullable=True))
    op.add_column('EVENIMENT', sa.Column('LINK_LOC', sa.String(length=500), nullable=True))
    op.add_column('EVENIMENT', sa.Column('LINK', sa.String(length=500), nullable=True))
    op.create_check_constraint(
        op.f('ck_EVENIMENT_tip_loc'), 'EVENIMENT', '"TIP_LOC" IS NULL OR "TIP_LOC" IN (\'sala\', \'online\', \'extern\')'
    )
    # evenimentele existente: cu sală rezervată → „sala”; cu loc scris → „online” dacă așa scrie, altfel „extern”
    op.execute(
        'UPDATE "EVENIMENT" e SET "TIP_LOC" = \'sala\' '
        'WHERE EXISTS (SELECT 1 FROM "REZERVARE_SALA" r WHERE r."ID_EVENIMENT" = e."ID")'
    )
    op.execute(
        'UPDATE "EVENIMENT" SET "TIP_LOC" = CASE WHEN "LOC" ILIKE \'%online%\' THEN \'online\' ELSE \'extern\' END '
        'WHERE "TIP_LOC" IS NULL AND "LOC" IS NOT NULL'
    )
    _tipuri(NOI)


def downgrade() -> None:
    # publicurile noi nu au echivalent vechi: „studenti” devine „conectati”, filtrele pe specializare dispar
    for tabel in ("EVENIMENT_PUBLIC", "REZERVARE_PUBLIC"):
        op.execute(f'DELETE FROM "{tabel}" WHERE "TIP" = \'spec\'')
        op.execute(f'UPDATE "{tabel}" SET "TIP" = \'conectati\' WHERE "TIP" = \'studenti\'')
    _tipuri(VECHI)
    op.drop_constraint(op.f('ck_EVENIMENT_tip_loc'), 'EVENIMENT', type_='check')
    op.drop_column('EVENIMENT', 'LINK')
    op.drop_column('EVENIMENT', 'LINK_LOC')
    op.drop_column('EVENIMENT', 'TIP_LOC')
