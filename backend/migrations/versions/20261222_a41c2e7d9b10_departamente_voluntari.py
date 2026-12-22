"""departamentele voluntarilor: DEPARTAMENT, VOLUNTAR_TRAINING, DEPARTAMENT_PRESETAT, USER.ID_DEPARTAMENT

Revision ID: a41c2e7d9b10
Revises: 7c3d9a1e4b52
Create Date: 2026-12-22

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a41c2e7d9b10"
down_revision = "7c3d9a1e4b52"
branch_labels = None
depends_on = None

#: Departamentele de pornire (cheie, nume, culoare); se schimbă din „Customizează interfața”.
INITIALE = (
    ("design-pr", "Design & PR", "#f472b6"),
    ("educational", "Educațional", "#4cc9f0"),
    ("human-resources", "Human Resources", "#6ee06a"),
    ("management-fundraising", "Management & Fundraising", "#ffd23f"),
)


def upgrade() -> None:
    dep = op.create_table(
        "DEPARTAMENT",
        sa.Column("ID", sa.Integer(), nullable=False),
        sa.Column("CHEIE", sa.String(length=30), nullable=False),
        sa.Column("NUME", sa.String(length=60), nullable=False),
        sa.Column("CULOARE", sa.String(length=7), nullable=False),
        sa.Column("ORDINE", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ACTIV", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("ID", name=op.f("pk_DEPARTAMENT")),
        sa.UniqueConstraint("CHEIE", name=op.f("uq_DEPARTAMENT_CHEIE")),
    )
    op.bulk_insert(dep, [{"CHEIE": c, "NUME": n, "CULOARE": k, "ORDINE": i} for i, (c, n, k) in enumerate(INITIALE)])
    op.create_table(
        "VOLUNTAR_TRAINING",
        sa.Column("ID_USER", sa.Integer(), nullable=False),
        sa.Column("ID_DEPARTAMENT", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["ID_DEPARTAMENT"], ["DEPARTAMENT.ID"], name=op.f("fk_VOLUNTAR_TRAINING_ID_DEPARTAMENT_DEPARTAMENT"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ID_USER"], ["USER.ID"], name=op.f("fk_VOLUNTAR_TRAINING_ID_USER_USER"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("ID_USER", "ID_DEPARTAMENT", name=op.f("pk_VOLUNTAR_TRAINING")),
    )
    op.create_index(op.f("ix_VOLUNTAR_TRAINING_ID_DEPARTAMENT"), "VOLUNTAR_TRAINING", ["ID_DEPARTAMENT"])
    op.create_table(
        "DEPARTAMENT_PRESETAT",
        sa.Column("EMAIL", sa.String(length=180), nullable=False),
        sa.Column("ID_DEPARTAMENT", sa.Integer(), nullable=False),
        sa.Column("CREAT_DE", sa.String(length=120), nullable=False),
        sa.Column("CREAT_LA", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["ID_DEPARTAMENT"], ["DEPARTAMENT.ID"], name=op.f("fk_DEPARTAMENT_PRESETAT_ID_DEPARTAMENT_DEPARTAMENT"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("EMAIL", name=op.f("pk_DEPARTAMENT_PRESETAT")),
    )
    op.add_column("USER", sa.Column("ID_DEPARTAMENT", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_USER_ID_DEPARTAMENT"), "USER", ["ID_DEPARTAMENT"])
    op.create_foreign_key(op.f("fk_USER_ID_DEPARTAMENT_DEPARTAMENT"), "USER", "DEPARTAMENT", ["ID_DEPARTAMENT"], ["ID"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint(op.f("fk_USER_ID_DEPARTAMENT_DEPARTAMENT"), "USER", type_="foreignkey")
    op.drop_index(op.f("ix_USER_ID_DEPARTAMENT"), table_name="USER")
    op.drop_column("USER", "ID_DEPARTAMENT")
    op.drop_table("DEPARTAMENT_PRESETAT")
    op.drop_index(op.f("ix_VOLUNTAR_TRAINING_ID_DEPARTAMENT"), table_name="VOLUNTAR_TRAINING")
    op.drop_table("VOLUNTAR_TRAINING")
    op.drop_table("DEPARTAMENT")
