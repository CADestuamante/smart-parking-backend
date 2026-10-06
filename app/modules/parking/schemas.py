from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime

# --- PARKING LOT SCHEMAS ---
class ParkingLotBase(BaseModel):
    name: str = Field(..., max_length=100)
    address: str = Field(..., max_length=255)
    district: str = Field(..., min_length=2, max_length=50, description="Quan/huyen tai Da Nang")
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    total_slots: int = Field(0, ge=0)
    available_slots: int = Field(0, ge=0)
    status: str = Field("PENDING", pattern="^(PENDING|APPROVED|REJECTED)$")

class ParkingLotCreate(ParkingLotBase):
    pass

class ParkingLotResponse(ParkingLotBase):
    id: int
    district: Optional[str] = None
    owner_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)