def test_register_and_login_returns_token(client):
    register = client.post(
        "/users/",
        json={
            "full_name": "New Driver",
            "phone": "0900000010",
            "email": "new-driver@example.com",
            "password": "secure-password",
            "role": "admin",
        },
    )

    assert register.status_code == 201
    assert register.json()["role"] == "DRIVER"
    assert "password" not in register.json()

    login = client.post(
        "/users/login",
        data={"username": "new-driver@example.com", "password": "secure-password"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["access_token"]


def test_invalid_credentials_are_rejected(client, users):
    response = client.post(
        "/users/login",
        data={"username": "driver@test.local", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Email hoặc mật khẩu không chính xác"


def test_invalid_stored_hash_is_rejected_as_unauthorized(client, db):
    from app.modules.users.models import User

    db.add(
        User(
            full_name="Broken Hash",
            phone="0900000011",
            email="broken-hash@example.com",
            hashed_password="123456",
            role="DRIVER",
        )
    )
    db.commit()

    response = client.post(
        "/users/login",
        data={"username": "broken-hash@example.com", "password": "123456"},
    )

    assert response.status_code == 401


def test_driver_cannot_access_admin_user_list(client, auth_headers):
    response = client.get("/users/", headers=auth_headers["driver"])
    assert response.status_code == 403


def test_authenticated_user_can_read_profile(client, auth_headers):
    response = client.get("/users/me", headers=auth_headers["driver"])
    assert response.status_code == 200
    assert response.json()["email"] == "driver@example.com"

def test_reputation_history_is_only_available_to_drivers(client, auth_headers):
    driver_history = client.get("/users/me/reputation-history", headers=auth_headers["driver"])
    assert driver_history.status_code == 200
    assert driver_history.json()["reputation_score"] == 100
    assert driver_history.json()["entries"] == []

    admin_history = client.get("/users/me/reputation-history", headers=auth_headers["admin"])
    assert admin_history.status_code == 403

def test_admin_can_create_manager_account(client, auth_headers):
    response = client.post(
        "/users/manage",
        json={
            "full_name": "New Manager",
            "phone": "0900000098",
            "email": "new-manager@example.com",
            "password": "manager-password",
            "role": "MANAGER",
        },
        headers=auth_headers["admin"],
    )
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "MANAGER"

def test_admin_can_list_and_update_driver_without_changing_role_or_password(client, auth_headers):
    listed = client.get("/users/?role=DRIVER", headers=auth_headers["admin"])
    assert listed.status_code == 200
    assert listed.json()
    assert all(driver["role"] == "DRIVER" for driver in listed.json())
    driver_id = listed.json()[0]["id"]

    updated = client.patch(
        f"/users/drivers/{driver_id}",
        json={
            "full_name": "Updated Driver",
            "email": "driver@example.com",
            "phone": "0900000001",
        },
        headers=auth_headers["admin"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Updated Driver"
    assert updated.json()["role"] == "DRIVER"

    login = client.post(
        "/users/login",
        data={"username": "driver@example.com", "password": "driver-password"},
    )
    assert login.status_code == 200

def test_admin_cannot_delete_driver_with_reservation_history(client, auth_headers, parking_setup):
    reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": parking_setup["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert reservation.status_code == 201, reservation.text
    driver = client.get("/users/me", headers=auth_headers["driver"]).json()

    deleted = client.delete(f"/users/drivers/{driver['id']}", headers=auth_headers["admin"])
    assert deleted.status_code == 409

def test_admin_can_lock_and_unlock_driver_account(client, auth_headers):
    driver = client.get("/users/me", headers=auth_headers["driver"]).json()

    locked = client.patch(
        f"/users/drivers/{driver['id']}/status",
        json={"is_active": False},
        headers=auth_headers["admin"],
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["is_active"] is False

    blocked_login = client.post(
        "/users/login",
        data={"username": "driver@example.com", "password": "driver-password"},
    )
    assert blocked_login.status_code == 403

    blocked_old_token = client.get("/users/me", headers=auth_headers["driver"])
    assert blocked_old_token.status_code == 401

    listed = client.get("/users/?role=DRIVER", headers=auth_headers["admin"])
    assert listed.status_code == 200
    assert listed.json()[0]["is_active"] is False

    unlocked = client.patch(
        f"/users/drivers/{driver['id']}/status",
        json={"is_active": True},
        headers=auth_headers["admin"],
    )
    assert unlocked.status_code == 200, unlocked.text
    assert unlocked.json()["is_active"] is True

    restored_login = client.post(
        "/users/login",
        data={"username": "driver@example.com", "password": "driver-password"},
    )
    assert restored_login.status_code == 200

def test_manager_can_self_register(client):
    response = client.post(
        "/users/manager-register",
        json={
            "full_name": "Self Registered Manager",
            "phone": "0900000096",
            "email": "self-manager@example.com",
            "password": "manager-password",
            "role": "DRIVER",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "MANAGER"

def test_admin_can_read_audit_logs_but_driver_cannot(client, auth_headers):
    created = client.post(
        "/users/manage",
        json={
            "full_name": "Audited Manager",
            "phone": "0900000097",
            "email": "audited-manager@example.com",
            "password": "manager-password",
            "role": "MANAGER",
        },
        headers=auth_headers["admin"],
    )
    assert created.status_code == 201, created.text
    admin_logs = client.get("/audit-logs/", headers=auth_headers["admin"])
    assert admin_logs.status_code == 200
    assert any(log["action"] == "CREATE_USER" for log in admin_logs.json())

    driver_logs = client.get("/audit-logs/", headers=auth_headers["driver"])
    assert driver_logs.status_code == 403

def test_login_is_throttled_after_repeated_failures(client):
    email = "unknown-rate-limit@example.com"
    for _ in range(5):
        response = client.post(
            "/users/login",
            data={"username": email, "password": "wrong-password"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/users/login",
        data={"username": email, "password": "wrong-password"},
    )
    assert blocked.status_code == 429
