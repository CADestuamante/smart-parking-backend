"""Enforce unique online booking codes.

Revision ID: 20261002_04
Revises: 20261002_03
"""
from alembic import op
import sqlalchemy as sa

revision = "20261002_04"
down_revision = "20261002_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("reservations")}
    if "uq_reservations_booking_code" not in constraints:
        op.create_unique_constraint(
            "uq_reservations_booking_code",
            "reservations",
            ["booking_code"],
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("reservations")}
    if "uq_reservations_booking_code" in constraints:
        op.drop_constraint("uq_reservations_booking_code", "reservations", type_="unique")
