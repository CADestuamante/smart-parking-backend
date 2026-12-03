import os

os.environ["DATABASE_URL"] = "sqlite:///./test_smart_parking.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["TESTING"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.modules.parking import models as parking_models
from app.modules.reservations import models as reservation_models
from app.modules.payments import models as payment_models
from app.modules.audit import models as audit_models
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
        session.query(audit_models.AuditLog).delete()
        session.query(user_models.ReputationHistory).delete()
        session.query(payment_models.Payment).delete()
        session.query(reservation_models.Reservation).delete()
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
        role="DRIVER",
    )
    admin = user_models.User(
        full_name="Test Admin",
        phone="0900000002",
        email="admin@example.com",
        hashed_password=hash_password("admin-password"),
        role="ADMIN",
    )
    manager = user_models.User(
        full_name="Test Manager",
        phone="0900000003",
        email="manager@example.com",
        hashed_password=hash_password("manager-password"),
        role="MANAGER",
    )
    db.add_all([driver, admin, manager])
    db.commit()
    db.refresh(driver)
    db.refresh(admin)
    return {"driver": driver, "admin": admin, "manager": manager}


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
        "manager": login("manager@example.com", "manager-password"),
    }


@pytest.fixture()
def other_manager_headers(client, auth_headers):
    registration = client.post(
        "/users/manager-register",
        json={
            "full_name": "Other Manager",
            "phone": "0900000099",
            "email": "other-manager@example.com",
            "password": "other-manager-password",
        },
    )
    assert registration.status_code == 201, registration.text
    login = client.post(
        "/users/login",
        data={"username": "other-manager@example.com", "password": "other-manager-password"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture()
def parking_setup(client, auth_headers):
    lot_response = client.post(
        "/parking/lots/",
        json={
            "name": "Test Parking",
            "address": "1 Test Street",
            "district": "Thanh Khe",
            "latitude": 16.0678,
            "longitude": 108.2208,
            "total_slots": 2,
            "available_slots": 2,
        },
        headers=auth_headers["manager"],
    )
    assert lot_response.status_code == 201, lot_response.text
    lot = lot_response.json()
    approved = client.put(
        f"/parking/lots/{lot['id']}/approve",
        headers=auth_headers["admin"],
    )
    assert approved.status_code == 200, approved.text
    lot = approved.json()
    return lot
