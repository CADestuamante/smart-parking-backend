from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.modules.parking.schemas import ParkingSlotResponse
from app.modules.users.schemas import UserResponse

class ReservationBase(BaseModel):
    start_time: datetime
    end_time: datetime

class ReservationCreate(ReservationBase):
    user_id: int
    slot_id: int

class ReservationResponse(ReservationBase):
    id: int
    user_id: int
    slot_id: int
    total_price: Optional[float] = 0.0
    status: str
    created_at: datetime
    user: Optional[UserResponse] = None
    slot: Optional[ParkingSlotResponse] = None

    class Config:
        from_attributes = True