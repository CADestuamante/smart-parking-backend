"""Add payment history for completed reservations.

Revision ID: 20261002_05
Revises: 20261002_04
"""
from alembic import op
import sqlalchemy as sa

revision = "20261002_05"
down_revision = "20261002_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "payments" in inspector.get_table_names():
        return
    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PAID"),
        sa.Column("transaction_reference", sa.String(length=100), nullable=True),
        sa.Column("confirmed_by", sa.Integer(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["confirmed_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["reservation_id"], ["reservations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reservation_id", name="uq_payments_reservation_id"),
    )
    op.create_index("ix_payments_id", "payments", ["id"], unique=False)


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "payments" in inspector.get_table_names():
        op.drop_index("ix_payments_id", table_name="payments")
        op.drop_table("payments")
