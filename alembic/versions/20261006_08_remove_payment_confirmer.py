"""Remove payment-level confirmer tracking.

Revision ID: 20261006_08
Revises: 20261002_07
"""
from alembic import op
import sqlalchemy as sa

revision = "20261006_08"
down_revision = "20261002_07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("payments")}
    if "confirmed_by" in columns:
        op.drop_constraint("payments_confirmed_by_fkey", "payments", type_="foreignkey")
        op.drop_column("payments", "confirmed_by")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("payments")}
    if "confirmed_by" not in columns:
        op.add_column("payments", sa.Column("confirmed_by", sa.Integer(), nullable=True))
        op.create_foreign_key(
            "payments_confirmed_by_fkey",
            "payments",
            "users",
            ["confirmed_by"],
            ["id"],
        )
