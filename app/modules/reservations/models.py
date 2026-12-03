from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class Reservation(Base):
    __tablename__ = "reservations"

    id: int = Column(Integer, primary_key=True, index=True)
    user_id: int | None = Column(Integer, ForeignKey("users.id"), nullable=True)
    parking_lot_id: int = Column(Integer, ForeignKey("parking_lots.id"), nullable=False)
    start_time: datetime = Column(DateTime(timezone=True), nullable=False)
    end_time: datetime = Column(DateTime(timezone=True), nullable=False)
    total_price: Numeric = Column(Numeric(12, 2), default=0, nullable=False)
    # HOLDING -> CHECKED_IN -> COMPLETED; EXPIRED is used for bookings not used in time.
    status: str = Column(String(20), default="HOLDING", nullable=False)
    booking_code: str | None = Column(String(4), nullable=True)
    license_plate: str | None = Column(String(20), nullable=True)
    guest_phone: str | None = Column(String(15), nullable=True)
    booking_type: str = Column(String(10), default="ONLINE", nullable=False)
    payment_method: str | None = Column(String(20), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="reservations")
    parking_lot = relationship("ParkingLot", back_populates="reservations")
    payment = relationship("Payment", back_populates="reservation", uselist=False)

    @property
    def parking_lot_name(self) -> str:
        return self.parking_lot.name

    __table_args__ = (
        UniqueConstraint("booking_code", name="uq_reservations_booking_code"),
    )