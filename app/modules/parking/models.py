from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class ParkingLot(Base):
    __tablename__ = "parking_lots"

    id: int = Column(Integer, primary_key=True, index=True)
    name: str = Column(String(100), nullable=False)
    address: str = Column(String(255), nullable=False)
    district: str | None = Column(String(50), nullable=True, index=True)
    total_slots: int = Column(Integer, default=0, nullable=False)
    available_slots: int = Column(Integer, default=0, nullable=False)
    hourly_rate: Decimal = Column(Numeric(12, 2), default=Decimal("20000.00"), nullable=False)
    status: str = Column(String(20), default="PENDING", nullable=False)
    is_banned: bool = Column(Boolean, default=False, nullable=False)
    is_operational: bool = Column(Boolean, default=True, nullable=False)
    latitude: float | None = Column(Float, nullable=True)
    longitude: float | None = Column(Float, nullable=True)
    owner_id: int | None = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    reservations = relationship("Reservation", back_populates="parking_lot")
    owner = relationship("User", back_populates="parking_lots")

    __table_args__ = (
        CheckConstraint("available_slots >= 0", name="ck_parking_lots_available_slots_non_negative"),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_parking_lots_status",
        ),
    )


class ParkingLotManagerRequest(Base):
    __tablename__ = "parking_lot_manager_requests"

    id: int = Column(Integer, primary_key=True, index=True)
    parking_lot_id: int = Column(Integer, ForeignKey("parking_lots.id"), nullable=False, index=True)
    manager_id: int = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    request_type: str = Column(String(30), nullable=False)
    message: str | None = Column(String(1000), nullable=True)
    status: str = Column(String(20), default="OPEN", nullable=False, index=True)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))