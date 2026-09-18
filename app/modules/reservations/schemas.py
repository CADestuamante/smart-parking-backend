from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional
from decimal import Decimal

class ReservationBase(BaseModel):
    slot_id: int = Field(..., description="ID vị trí ô đỗ xe")
    start_time: datetime = Field(..., description="Thời gian bắt đầu gửi xe")
    end_time: datetime = Field(..., description="Thời gian dự kiến lấy xe")

class ReservationCreate(ReservationBase):
    hourly_rate: Optional[Decimal] = Field(Decimal("20000.00"), gt=0, description="Giá gửi xe 1 giờ")

class ReservationResponse(ReservationBase):
    id: int
    user_id: int
    total_price: float
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)