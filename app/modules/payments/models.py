from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.core.database import Base


class Payment(Base):
    __tablename__ = "payments"

    id: int = Column(Integer, primary_key=True, index=True)
    reservation_id: int = Column(Integer, ForeignKey("reservations.id"), nullable=False)
    amount: Numeric = Column(Numeric(12, 2), nullable=False)
    payment_method: str = Column(String(20), nullable=False)
    status: str = Column(String(20), default="PAID", nullable=False)
    transaction_reference: str | None = Column(String(100), nullable=True)
    confirmed_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    reservation = relationship("Reservation", back_populates="payment")

    __table_args__ = (
        UniqueConstraint("reservation_id", name="uq_payments_reservation_id"),
    )
