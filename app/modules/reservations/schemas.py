from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional
from decimal import Decimal

class ReservationBase(BaseModel):
    parking_lot_id: int = Field(..., description="ID bãi đỗ xe")
    start_time: datetime = Field(..., description="Thời gian bắt đầu gửi xe")
    end_time: datetime = Field(..., description="Thời gian dự kiến lấy xe")
    booking_code: Optional[str] = Field(None, min_length=4, max_length=4)
    license_plate: Optional[str] = Field(None, max_length=20)
    guest_phone: Optional[str] = Field(None, max_length=15)
    booking_type: str = Field("ONLINE", pattern="^(ONLINE|WALK_IN)$")
    payment_method: Optional[str] = Field(None, pattern="^(CASH|BANK_TRANSFER)$")

class ReservationCreate(ReservationBase):
    license_plate: str = Field(..., max_length=20)
    guest_phone: str = Field(..., max_length=15)
    hourly_rate: Optional[Decimal] = Field(Decimal("20000.00"), gt=0, description="Giá gửi xe 1 giờ")

class WalkInCreate(BaseModel):
    parking_lot_id: int
    license_plate: str = Field(..., max_length=20)
    guest_phone: Optional[str] = Field(None, max_length=15)
    hourly_rate: Optional[Decimal] = Field(Decimal("20000.00"), gt=0)

class GateCheckIn(BaseModel):
    booking_code: str = Field(..., min_length=4, max_length=4)
    guest_phone: str = Field(..., max_length=15)
    license_plate: str = Field(..., max_length=20)

class PaymentConfirmation(BaseModel):
    payment_method: str = Field(..., pattern="^(CASH|BANK_TRANSFER)$")
    transaction_reference: Optional[str] = Field(None, max_length=100)

class ManagerReservationUpdate(BaseModel):
    license_plate: Optional[str] = Field(None, max_length=20)
    guest_phone: Optional[str] = Field(None, max_length=15)

class ReservationResponse(ReservationBase):
    id: int
    user_id: Optional[int]
    total_price: float
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)