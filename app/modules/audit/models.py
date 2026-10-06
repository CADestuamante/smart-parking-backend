from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: int = Column(Integer, primary_key=True, index=True)
    actor_id: int | None = Column(Integer, ForeignKey("users.id"), nullable=True)
    action: str = Column(String(50), nullable=False)
    resource_type: str = Column(String(50), nullable=False)
    resource_id: int | None = Column(Integer, nullable=True)
    details: str | None = Column(Text, nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
