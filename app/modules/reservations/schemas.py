from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional
from decimal import Decimal

class ReservationBase(BaseModel):
    parking_lot_id: int = Field(..., description="ID bãi đỗ xe")
    start_time: datetime = Field(..., description="Thời gian bắt đầu gửi xe")
    end_time: Optional[datetime] = Field(None, description="Thời gian checkout thực tế")
    booking_code: Optional[str] = Field(None, min_length=4, max_length=4)
    license_plate: Optional[str] = Field(None, max_length=20)
    guest_phone: Optional[str] = Field(None, max_length=15)
    booking_type: str = Field("ONLINE", pattern="^(ONLINE|WALK_IN)$")
    payment_method: Optional[str] = Field(None, pattern="^(CASH|BANK_TRANSFER)$")

class ReservationCreate(BaseModel):
    parking_lot_id: int = Field(..., description="ID bãi đỗ xe")
    license_plate: str = Field(..., max_length=20)
    guest_phone: str = Field(..., max_length=15)
    booking_type: str = Field("ONLINE", pattern="^(ONLINE|WALK_IN)$")
    payment_method: Optional[str] = Field(None, pattern="^(CASH|BANK_TRANSFER)$")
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
    amount: Decimal = Field(..., gt=0)

class CheckoutQuote(BaseModel):
    amount: float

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