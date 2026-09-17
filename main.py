from fastapi import FastAPI
from app.core.database import engine, Base

# 1. Import toàn bộ Models để SQLAlchemy ghi nhận cấu trúc bảng
from app.modules.users import models as user_models
from app.modules.parking import models as parking_models
from app.modules.reservations import models as reservation_models

from app.modules.users.router import router as user_router

# 2. Khởi tạo toàn bộ các bảng dưới CSDL PostgreSQL
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Smart Parking API",
    description="Hệ thống Backend Quản lý Bãi đỗ xe Thông minh",
    version="1.0.0"
)

app.include_router(user_router)

@app.get("/")
def root():
    return {"message": "Chào mừng đến với Smart Parking API!"}