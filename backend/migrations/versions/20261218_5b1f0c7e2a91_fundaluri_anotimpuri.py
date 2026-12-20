"""fundalurile anotimpurilor: frunze, petale, licurici

Revision ID: 5b1f0c7e2a91
Revises: 048015b71edd
Create Date: 2026-12-18

"""
from __future__ import annotations

from alembic import op

revision = "5b1f0c7e2a91"
down_revision = "048015b71edd"
branch_labels = None
depends_on = None

VECHI = ("sanie", "dubita", "zapada", "valuri", "stele")
NOI = (*VECHI, "frunze", "petale", "licurici")


def _constrangere(valori: tuple[str, ...]) -> None:
    lista = ", ".join(f"'{v}'" for v in valori)
    op.drop_constraint(op.f("ck_TEMA_INTERFATA_cheie_predefinita"), "TEMA_INTERFATA", type_="check")
    op.create_check_constraint(
        op.f("ck_TEMA_INTERFATA_cheie_predefinita"),
        "TEMA_INTERFATA",
        f'"CHEIE_PREDEFINITA" IS NULL OR "CHEIE_PREDEFINITA" IN ({lista})',
    )


def upgrade() -> None:
    _constrangere(NOI)


def downgrade() -> None:
    # temele cu desenele noi nu mai au loc în vechea listă
    op.execute(
        """DELETE FROM "TEMA_INTERFATA" WHERE "CHEIE_PREDEFINITA" IN ('frunze', 'petale', 'licurici')"""
    )
    _constrangere(VECHI)
