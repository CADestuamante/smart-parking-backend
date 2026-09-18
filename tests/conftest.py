import os

os.environ["DATABASE_URL"] = "sqlite:///./test_smart_parking.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["AUTO_CREATE_TABLES"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.modules.parking import models as parking_models
from app.modules.reservations import models as reservation_models
from app.modules.users import models as user_models
from app.core.security import hash_password
from main import app


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def create_test_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    session = TestingSessionLocal()
    try:
        session.query(reservation_models.Reservation).delete()
        session.query(parking_models.ParkingSlot).delete()
        session.query(parking_models.ParkingLot).delete()
        session.query(user_models.User).delete()
        session.commit()
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def client():
    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def users(db):
    driver = user_models.User(
        full_name="Test Driver",
        phone="0900000001",
        email="driver@example.com",
        hashed_password=hash_password("driver-password"),
        role="driver",
    )
    admin = user_models.User(
        full_name="Test Admin",
        phone="0900000002",
        email="admin@example.com",
        hashed_password=hash_password("admin-password"),
        role="admin",
    )
    db.add_all([driver, admin])
    db.commit()
    db.refresh(driver)
    db.refresh(admin)
    return {"driver": driver, "admin": admin}


@pytest.fixture()
def auth_headers(client, users):
    def login(email, password):
        response = client.post(
            "/users/login",
            data={"username": email, "password": password},
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return {
        "driver": login("driver@example.com", "driver-password"),
        "admin": login("admin@example.com", "admin-password"),
    }


@pytest.fixture()
def parking_setup(client, auth_headers):
    lot_response = client.post(
        "/parking/lots/",
        json={
            "name": "Test Parking",
            "address": "1 Test Street",
            "latitude": 10.7769,
            "longitude": 106.7009,
            "total_slots": 2,
        },
        headers=auth_headers["admin"],
    )
    assert lot_response.status_code == 201, lot_response.text
    lot = lot_response.json()

    slot_response = client.post(
        "/parking/slots/",
        json={
            "parking_lot_id": lot["id"],
            "slot_number": "A01",
            "price_per_hour": 20000,
            "is_available": True,
        },
        headers=auth_headers["admin"],
    )
    assert slot_response.status_code == 201, slot_response.text
    return lot, slot_response.json()
