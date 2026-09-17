from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base

class ParkingLot(Base):
    __tablename__ = "parking_lots"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    address = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    total_slots = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Quan hệ 1-N với bảng parking_slots
    slots = relationship("ParkingSlot", back_populates="lot", cascade="all, delete-orphan")


class ParkingSlot(Base):
    __tablename__ = "parking_slots"

    id = Column(Integer, primary_key=True, index=True)
    lot_id = Column(Integer, ForeignKey("parking_lots.id", ondelete="CASCADE"), nullable=False)
    slot_number = Column(String(20), nullable=False)
    status = Column(String(20), default="available")  # available / occupied / reserved
    price_per_hour = Column(Float, nullable=False, default=10000.0)

    # Quan hệ ngược lại với parking_lots
    lot = relationship("ParkingLot", back_populates="slots")
    # Quan hệ 1-N với reservations
    reservations = relationship("Reservation", back_populates="slot")