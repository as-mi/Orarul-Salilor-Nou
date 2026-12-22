"""categoriile ședință, ieșire, bootcamp pentru evenimente

Revision ID: c63e4a9f1d32
Revises: b52d3f8e0c21
Create Date: 2026-12-22

"""
from __future__ import annotations

from alembic import op

revision = "c63e4a9f1d32"
down_revision = "b52d3f8e0c21"
branch_labels = None
depends_on = None

VECHI = ("activitate", "termen", "inscriere", "altul")
NOI = ("activitate", "termen", "inscriere", "sedinta", "iesire", "bootcamp", "altul")


def _constrangere(valori: tuple[str, ...]) -> None:
    lista = ", ".join(f"'{v}'" for v in valori)
    op.drop_constraint(op.f("ck_EVENIMENT_categorie"), "EVENIMENT", type_="check")
    op.create_check_constraint(op.f("ck_EVENIMENT_categorie"), "EVENIMENT", f'"CATEGORIE" IN ({lista})')


def upgrade() -> None:
    _constrangere(NOI)


def downgrade() -> None:
    op.execute("""UPDATE "EVENIMENT" SET "CATEGORIE" = 'activitate' WHERE "CATEGORIE" IN ('sedinta', 'iesire', 'bootcamp')""")
    _constrangere(VECHI)
