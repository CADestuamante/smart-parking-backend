from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: Optional[str] = Field(None, pattern=r"^\d{10,11}$")
    email: EmailStr
    role: str = "DRIVER"

class UserCreate(UserBase):
    password: str = Field(..., min_length=6)

class AdminUserCreate(UserBase):
    role: str = Field(..., pattern="^(ADMIN|MANAGER|DRIVER)$")
    password: str = Field(..., min_length=6)

class DriverUpdate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: Optional[str] = Field(None, pattern=r"^\d{10,11}$")
    email: EmailStr

class DriverStatusUpdate(BaseModel):
    is_active: bool

class UserResponse(UserBase):
    id: int
    is_active: bool
    reputation_score: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ReputationChangeResponse(BaseModel):
    id: int
    reservation_id: Optional[int]
    points_delta: int
    reason: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class DriverReputationHistoryResponse(BaseModel):
    reputation_score: int
    entries: list[ReputationChangeResponse]

# Schemas dành riêng cho JWT Token
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None