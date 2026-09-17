from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# --- SLOT SCHEMAS ---
class ParkingSlotBase(BaseModel):
    slot_number: str = Field(..., max_length=20)
    status: Optional[str] = "available"
    price_per_hour: float = Field(..., gt=0)

class ParkingSlotCreate(ParkingSlotBase):
    lot_id: int

class ParkingSlotResponse(ParkingSlotBase):
    id: int
    lot_id: int

    class Config:
        from_attributes = True


# --- PARKING LOT SCHEMAS ---
class ParkingLotBase(BaseModel):
    name: str = Field(..., max_length=100)
    address: str = Field(..., max_length=255)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    total_slots: Optional[int] = 0

class ParkingLotCreate(ParkingLotBase):
    pass

class ParkingLotResponse(ParkingLotBase):
    id: int
    created_at: datetime
    slots: List[ParkingSlotResponse] = []

    class Config:
        from_attributes = True