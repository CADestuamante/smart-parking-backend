from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id: int = Column(Integer, primary_key=True, index=True)
    full_name: str = Column(String(100), nullable=False)
    phone: str | None = Column(String(15), unique=True, index=True, nullable=True)
    email: str = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password: str = Column(String(255), nullable=False)
    role: str = Column(String(20), default="DRIVER", nullable=False)
    is_active: bool = Column(Boolean, default=True, nullable=False)
    reputation_score: int = Column(Integer, default=100, nullable=False)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        CheckConstraint("role IN ('ADMIN', 'MANAGER', 'DRIVER')", name="ck_users_role"),
        CheckConstraint("reputation_score >= 0", name="ck_users_reputation_score"),
    )

    reservations = relationship("Reservation", back_populates="user")
    parking_lots = relationship("ParkingLot", back_populates="owner")


class ReputationHistory(Base):
    __tablename__ = "reputation_history"

    id: int = Column(Integer, primary_key=True, index=True)
    user_id: int = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reservation_id: int | None = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    points_delta: int = Column(Integer, nullable=False)
    reason: str = Column(String(120), nullable=False)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
