from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import engine, Base

from app.modules.users import models as user_models
from app.modules.reservations import models as reservation_models
from app.modules.parking import models as parking_models

from app.modules.users.router import router as user_router
from app.modules.reservations.router import router as reservation_router
from app.modules.parking.router import router as parking_router

if settings.AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Smart Parking API",
    description="Hệ thống Backend Quản lý Bãi đỗ xe Thông minh",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router)
app.include_router(reservation_router)
app.include_router(parking_router)

@app.get("/", tags=["Root"])
def read_root():
    return {"message": "Hệ thống Smart Parking API đã sẵn sàng hoạt động!"}