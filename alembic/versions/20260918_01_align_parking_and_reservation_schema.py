"""Align parking fields and reservation money type.

Revision ID: 20260918_01
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "20260918_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    lot_columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    slot_columns = {column["name"] for column in inspector.get_columns("parking_slots")}
    if "latitude" not in lot_columns:
        op.add_column("parking_lots", sa.Column("latitude", sa.Float(), nullable=True))
    if "longitude" not in lot_columns:
        op.add_column("parking_lots", sa.Column("longitude", sa.Float(), nullable=True))
    if "created_at" not in lot_columns:
        op.add_column("parking_lots", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    if "price_per_hour" not in slot_columns:
        op.add_column("parking_slots", sa.Column("price_per_hour", sa.Float(), nullable=False, server_default="20000"))
    if "parking_lot_id" not in slot_columns and "lot_id" in slot_columns:
        op.alter_column("parking_slots", "lot_id", new_column_name="parking_lot_id")
    if "is_available" not in slot_columns:
        op.add_column("parking_slots", sa.Column("is_available", sa.Boolean(), nullable=False, server_default=sa.true()))
        if "status" in slot_columns:
            op.execute("UPDATE parking_slots SET is_available = (status = 'available')")
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("parking_slots")}
    if "uq_parking_slot_number" not in constraints:
        op.create_unique_constraint("uq_parking_slot_number", "parking_slots", ["parking_lot_id", "slot_number"])
    op.alter_column(
        "reservations",
        "total_price",
        existing_type=sa.Float(),
        type_=sa.Numeric(12, 2),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "reservations",
        "total_price",
        existing_type=sa.Numeric(12, 2),
        type_=sa.Float(),
        existing_nullable=True,
    )
    op.drop_constraint("uq_parking_slot_number", "parking_slots", type_="unique")
    op.drop_column("parking_slots", "price_per_hour")
    op.drop_column("parking_lots", "created_at")
    op.drop_column("parking_lots", "longitude")
    op.drop_column("parking_lots", "latitude")
