"""responsable (assignee_id) y fecha limite (due_date) en tareas

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04

Las dos columnas son nullable: las tareas que ya existen quedan sin responsable y
sin fecha limite, sin perder ningun dato.

Se usa batch_alter_table porque SQLite no puede agregar una clave foranea con ALTER;
en PostgreSQL el modo batch hace el ALTER normal.
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

FK_NAME = "fk_tasks_assignee_id_users"


def upgrade() -> None:
    with op.batch_alter_table("tasks") as batch:
        batch.add_column(sa.Column("assignee_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("due_date", sa.Date(), nullable=True))
        batch.create_foreign_key(FK_NAME, "users", ["assignee_id"], ["id"])
        batch.create_index("ix_tasks_assignee_id", ["assignee_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch:
        batch.drop_index("ix_tasks_assignee_id")
        batch.drop_constraint(FK_NAME, type_="foreignkey")
        batch.drop_column("due_date")
        batch.drop_column("assignee_id")
