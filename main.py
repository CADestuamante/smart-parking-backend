import asyncio
import os
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.modules.reservations.crud import expire_holding_reservations

from app.modules.users import models as user_models
from app.modules.reservations import models as reservation_models
from app.modules.parking import models as parking_models
from app.modules.payments import models as payment_models
from app.modules.audit import models as audit_models

from app.modules.users.router import router as user_router
from app.modules.reservations.router import router as reservation_router
from app.modules.parking.router import router as parking_router
from app.modules.reports.router import router as reports_router
from app.modules.audit.router import router as audit_router

if settings.AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)

async def expire_reservations_loop():
    while True:
        db = SessionLocal()
        try:
            if expire_holding_reservations(db):
                db.commit()
        finally:
            db.close()
        await asyncio.sleep(30)

@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("TESTING", "false").lower() == "true":
        yield
        return
    expiry_task = asyncio.create_task(expire_reservations_loop())
    try:
        yield
    finally:
        expiry_task.cancel()
        with suppress(asyncio.CancelledError):
            await expiry_task

app = FastAPI(
    title="Smart Parking API",
    description="Hệ thống Backend Quản lý Bãi đỗ xe Thông minh",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router)
app.include_router(reservation_router)
app.include_router(parking_router)
app.include_router(reports_router)
app.include_router(audit_router)

@app.get("/", tags=["Root"])
def read_root():
    return {"message": "Hệ thống Smart Parking API đã sẵn sàng hoạt động!"}