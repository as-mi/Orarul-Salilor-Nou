"""tutoriate: disponibilitatea din ora in ora

Grila de disponibilitate trece de la intervale de 2 ore (8, 10, …, 18) la ore (8, 9, …, 20):
un rând vechi „8–10” devine două rânduri, 8–9 și 9–10, cu aceeași stare. La downgrade, fiecare
oră revine la intervalul de 2 ore care o conține (prima stare găsită), iar 20–21 se pierde.

Revision ID: d6552c82e6b1
Revises: e75b33816378
Create Date: 2026-12-29 23:36:28.168588
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from sqlalchemy.sql.elements import conv


revision: str = 'd6552c82e6b1'
down_revision: str | None = 'e75b33816378'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


T = '"APLICATIE_DISPONIBILITATE"'
#: numele final (fără convenția de denumire aplicată încă o dată)
CK = conv("ck_APLICATIE_DISPONIBILITATE_slot")


def upgrade() -> None:
    op.drop_constraint(CK, "APLICATIE_DISPONIBILITATE", type_="check")
    op.execute(f"""
        INSERT INTO {T} ("ID_APLICATIE", "ZI", "SLOT", "STARE")
        SELECT d."ID_APLICATIE", d."ZI", d."SLOT" + 1, d."STARE" FROM {T} d
        WHERE d."SLOT" IN (8, 10, 12, 14, 16, 18) AND NOT EXISTS (
            SELECT 1 FROM {T} e WHERE e."ID_APLICATIE" = d."ID_APLICATIE" AND e."ZI" = d."ZI" AND e."SLOT" = d."SLOT" + 1)
    """)
    op.create_check_constraint(CK, "APLICATIE_DISPONIBILITATE", '"SLOT" IN (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)')


def downgrade() -> None:
    op.drop_constraint(CK, "APLICATIE_DISPONIBILITATE", type_="check")
    # ora impară (și 20) trece la începutul intervalului ei, dacă acolo nu e deja un rând
    op.execute(f"""
        UPDATE {T} d SET "SLOT" = CASE WHEN d."SLOT" = 20 THEN 18 ELSE d."SLOT" - 1 END
        WHERE (d."SLOT" % 2 = 1 OR d."SLOT" = 20) AND NOT EXISTS (
            SELECT 1 FROM {T} e WHERE e."ID_APLICATIE" = d."ID_APLICATIE" AND e."ZI" = d."ZI"
            AND e."SLOT" = CASE WHEN d."SLOT" = 20 THEN 18 ELSE d."SLOT" - 1 END)
    """)
    op.execute(f'DELETE FROM {T} WHERE "SLOT" % 2 = 1 OR "SLOT" = 20')
    op.create_check_constraint(CK, "APLICATIE_DISPONIBILITATE", '"SLOT" IN (8, 10, 12, 14, 16, 18)')
