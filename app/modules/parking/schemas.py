from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from datetime import datetime

# --- SLOT SCHEMAS ---
class ParkingSlotBase(BaseModel):
    slot_number: str = Field(..., max_length=20)
    price_per_hour: float = Field(..., gt=0)
    is_available: bool = True

class ParkingSlotCreate(ParkingSlotBase):
    parking_lot_id: int

class ParkingSlotResponse(ParkingSlotBase):
    id: int
    parking_lot_id: int
    model_config = ConfigDict(from_attributes=True)


# --- PARKING LOT SCHEMAS ---
class ParkingLotBase(BaseModel):
    name: str = Field(..., max_length=100)
    address: str = Field(..., max_length=255)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    total_slots: int = Field(0, ge=0)

class ParkingLotCreate(ParkingLotBase):
    pass

class ParkingLotResponse(ParkingLotBase):
    id: int
    created_at: datetime
    slots: List[ParkingSlotResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)