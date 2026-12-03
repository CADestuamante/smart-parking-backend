import asyncio
import os
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.modules.reservations.crud import expire_holding_reservations

from app.modules.users import models as user_models
from app.modules.reservations import models as reservation_models
from app.modules.parking import models as parking_models
from app.modules.payments import models as payment_models
from app.modules.audit import models as audit_models
from app.core.security import hash_password

from app.modules.users.router import router as user_router
from app.modules.reservations.router import router as reservation_router
from app.modules.parking.router import router as parking_router
from app.modules.reports.router import router as reports_router
from app.modules.audit.router import router as audit_router

if settings.AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)


def ensure_user_active_column() -> None:
    inspector = inspect(engine)
    if inspector.has_table("users") and "is_active" not in {column["name"] for column in inspector.get_columns("users")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE"))


ensure_user_active_column()


def ensure_parking_banned_column() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("parking_lots"):
        return
    columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "is_banned" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE parking_lots ADD COLUMN is_banned BOOLEAN NOT NULL DEFAULT FALSE"))
    if "hourly_rate" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE parking_lots ADD COLUMN hourly_rate NUMERIC(12, 2) NOT NULL DEFAULT 20000.00"))
    if "is_operational" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE parking_lots ADD COLUMN is_operational BOOLEAN NOT NULL DEFAULT TRUE"))


ensure_parking_banned_column()


def reset_postgres_sequences() -> None:
    db = SessionLocal()
    try:
        if db.bind is None or db.bind.dialect.name != 'postgresql':
            return
        tables = ['users', 'parking_lots', 'reservations', 'payments', 'audit_logs']
        for table_name in tables:
            db.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{table_name}', 'id'), COALESCE((SELECT MAX(id) + 1 FROM {table_name}), 1), false);"
            ))
        db.commit()
    finally:
        db.close()


def seed_default_users() -> None:
    default_users = [
        {
            "full_name": "Test Driver",
            "phone": "0900000001",
            "email": "driver@example.com",
            "hashed_password": hash_password("driver-password"),
            "role": "DRIVER",
        },
        {
            "full_name": "Test Manager",
            "phone": "0900000003",
            "email": "manager@example.com",
            "hashed_password": hash_password("manager-password"),
            "role": "MANAGER",
        },
        {
            "full_name": "Test Admin",
            "phone": "0900000002",
            "email": "admin@example.com",
            "hashed_password": hash_password("admin-password"),
            "role": "ADMIN",
        },
    ]

    db = SessionLocal()
    try:
        for payload in default_users:
            existing = db.query(user_models.User).filter(user_models.User.email == payload["email"]).first()
            if existing is None:
                db.add(user_models.User(**payload))
        db.commit()
    finally:
        db.close()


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
    if os.getenv("TESTING", "false").lower() != "true":
        reset_postgres_sequences()
        seed_default_users()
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