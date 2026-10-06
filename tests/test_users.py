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
