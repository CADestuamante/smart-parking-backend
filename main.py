from fastapi import FastAPI
from app.core.database import engine, Base

import app.modules.users.models
import app.modules.parking.models
import app.modules.reservations.models

from app.modules.users.router import router as user_router
from app.modules.parking.router import router as parking_router
from app.modules.reservations.router import router as reservation_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Smart Parking API",
    description="Hệ thống Backend Quản lý Bãi đỗ xe Thông minh",
    version="1.0.0"
)

app.include_router(user_router)
app.include_router(parking_router)
app.include_router(reservation_router)

@app.get("/", tags=["Health Check"])
def root():
    return {"message": "Chào mừng đến với Smart Parking API!"}