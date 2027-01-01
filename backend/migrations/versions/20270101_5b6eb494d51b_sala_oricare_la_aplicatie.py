"""sala oricare la aplicatie

Revision ID: 5b6eb494d51b
Revises: 6713a51d1aa8
Create Date: 2027-01-01 18:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from sqlalchemy.sql.elements import conv


revision: str = '5b6eb494d51b'
down_revision: str | None = '6713a51d1aa8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: numele final (fără convenția de denumire aplicată încă o dată)
CK = conv("ck_APLICATIE_MATERIE_tip_sala")


def upgrade() -> None:
    # „Nu contează” la sala de care are nevoie tutorele (#59)
    op.drop_constraint(CK, 'APLICATIE_MATERIE', type_='check')
    op.create_check_constraint(
        CK, 'APLICATIE_MATERIE', """"TIP_SALA" IS NULL OR "TIP_SALA" IN ('seminar', 'laborator', 'oricare')""",
    )


def downgrade() -> None:
    # „Nu contează” nu cere laborator: la planificare a însemnat deja o sală de seminar
    op.execute("""UPDATE "APLICATIE_MATERIE" SET "TIP_SALA" = 'seminar' WHERE "TIP_SALA" = 'oricare'""")
    op.drop_constraint(CK, 'APLICATIE_MATERIE', type_='check')
    op.create_check_constraint(CK, 'APLICATIE_MATERIE', """"TIP_SALA" IS NULL OR "TIP_SALA" IN ('seminar', 'laborator')""")
