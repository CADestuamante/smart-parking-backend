"""Replace individual parking slots with aggregate lot capacity.

Revision ID: 20260930_02
Revises: 20260918_01
"""
from alembic import op
import sqlalchemy as sa

revision = "20260930_02"
down_revision = "20260918_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "reputation_score" not in user_columns:
        op.add_column("users", sa.Column("reputation_score", sa.Integer(), nullable=True, server_default="100"))
    if "role" not in user_columns:
        op.add_column("users", sa.Column("role", sa.String(length=20), nullable=True, server_default="DRIVER"))
    op.execute("UPDATE users SET role = UPPER(role) WHERE role IS NOT NULL")
    op.execute("UPDATE users SET reputation_score = 100 WHERE reputation_score IS NULL")

    lot_columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "available_slots" not in lot_columns:
        op.add_column("parking_lots", sa.Column("available_slots", sa.Integer(), nullable=True, server_default="0"))
        op.execute("UPDATE parking_lots SET available_slots = total_slots")
    if "status" not in lot_columns:
        op.add_column("parking_lots", sa.Column("status", sa.String(length=20), nullable=True, server_default="PENDING"))

    reservation_columns = {column["name"] for column in inspector.get_columns("reservations")}
    new_columns = {
        "parking_lot_id": sa.Column("parking_lot_id", sa.Integer(), nullable=True),
        "booking_code": sa.Column("booking_code", sa.String(length=4), nullable=True),
        "license_plate": sa.Column("license_plate", sa.String(length=20), nullable=True),
        "guest_phone": sa.Column("guest_phone", sa.String(length=15), nullable=True),
        "booking_type": sa.Column("booking_type", sa.String(length=10), nullable=True, server_default="ONLINE"),
        "payment_method": sa.Column("payment_method", sa.String(length=20), nullable=True),
    }
    for name, column in new_columns.items():
        if name not in reservation_columns:
            op.add_column("reservations", column)

    slot_columns = {column["name"] for column in inspector.get_columns("parking_slots")}
    if "slot_id" in reservation_columns and slot_columns:
        lot_column = "parking_lot_id" if "parking_lot_id" in slot_columns else "lot_id"
        op.execute(
            sa.text(
                f"UPDATE reservations SET parking_lot_id = "
                f"(SELECT {lot_column} FROM parking_slots WHERE parking_slots.id = reservations.slot_id)"
            )
        )

    op.alter_column("users", "role", existing_type=sa.String(length=20), nullable=False, server_default="DRIVER")
    op.alter_column(
        "users",
        "reputation_score",
        existing_type=sa.Integer(),
        nullable=False,
        server_default="100",
    )
    op.create_check_constraint("ck_users_role", "users", "role IN ('ADMIN', 'MANAGER', 'DRIVER')")
    op.create_check_constraint("ck_users_reputation_score", "users", "reputation_score >= 0")

    op.alter_column(
        "parking_lots",
        "available_slots",
        existing_type=sa.Integer(),
        nullable=False,
        server_default="0",
    )
    op.alter_column(
        "parking_lots",
        "status",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default="PENDING",
    )
    op.create_check_constraint(
        "ck_parking_lots_available_slots_non_negative",
        "parking_lots",
        "available_slots >= 0",
    )
    op.create_check_constraint(
        "ck_parking_lots_status",
        "parking_lots",
        "status IN ('PENDING', 'APPROVED', 'REJECTED')",
    )

    with op.batch_alter_table("reservations", recreate="always") as batch:
        batch.alter_column("user_id", existing_type=sa.Integer(), nullable=True)
        batch.alter_column("parking_lot_id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("booking_type", existing_type=sa.String(length=10), nullable=False, server_default="ONLINE")
        if "slot_id" in reservation_columns:
            batch.drop_column("slot_id")

    if "parking_slots" in inspector.get_table_names():
        op.drop_table("parking_slots")


def downgrade() -> None:
    raise NotImplementedError("Downgrade requires recreating parking slots from aggregate reservations")
