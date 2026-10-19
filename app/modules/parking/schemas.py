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
    latitude: Optional[float] = Field(None, ge=15.63, le=16.47, description="Vi do trong pham vi ban do mo rong 30 km")
    longitude: Optional[float] = Field(None, ge=107.62, le=108.63, description="Kinh do trong pham vi ban do mo rong 30 km")

class ParkingLotResponse(ParkingLotBase):
    id: int
    district: Optional[str] = None
    owner_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)