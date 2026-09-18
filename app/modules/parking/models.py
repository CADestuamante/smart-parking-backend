from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Float, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class ParkingLot(Base):
    __tablename__ = "parking_lots"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    address = Column(String(255), nullable=False)
    total_slots = Column(Integer, default=0)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    slots = relationship("ParkingSlot", back_populates="parking_lot")

class ParkingSlot(Base):
    __tablename__ = "parking_slots"

    id = Column(Integer, primary_key=True, index=True)
    slot_number = Column(String(20), nullable=False)
    is_available = Column(Boolean, default=True)
    price_per_hour = Column(Float, nullable=False, default=20000.0)
    parking_lot_id = Column(Integer, ForeignKey("parking_lots.id"), nullable=False)

    parking_lot = relationship("ParkingLot", back_populates="slots")
    reservations = relationship("Reservation", back_populates="slot")

    __table_args__ = (UniqueConstraint("parking_lot_id", "slot_number", name="uq_parking_slot_number"),)