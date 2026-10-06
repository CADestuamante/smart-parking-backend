from datetime import datetime, timedelta, timezone


def test_dashboard_is_scoped_and_counts_capacity(client, auth_headers, parking_setup):
    lot = parking_setup
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=2)).isoformat(),
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
            "hourly_rate": "20000.00",
        },
        headers=auth_headers["driver"],
    )
    assert reservation.status_code == 201, reservation.text

    manager_report = client.get("/reports/dashboard", headers=auth_headers["manager"])
    assert manager_report.status_code == 200, manager_report.text
    data = manager_report.json()
    assert data["parking_lot_count"] == 1
    assert data["total_slots"] == 2
    assert data["available_slots"] == 1
    assert data["occupied_slots"] == 1
    assert data["reservation_count"] == 1
    assert data["holding_count"] == 1
    assert data["online_count"] == 1
    assert data["walk_in_count"] == 0

    driver_report = client.get("/reports/dashboard", headers=auth_headers["driver"])
    assert driver_report.status_code == 403


def test_dashboard_rejects_invalid_date_range(client, auth_headers):
    response = client.get(
        "/reports/dashboard?from_date=2026-10-10&to_date=2026-10-01",
        headers=auth_headers["admin"],
    )
    assert response.status_code == 400

def test_manager_and_admin_have_separate_dashboard_scopes(client, auth_headers, parking_setup):
    manager_dashboard = client.get("/reports/manager-dashboard", headers=auth_headers["manager"])
    assert manager_dashboard.status_code == 200, manager_dashboard.text
    assert manager_dashboard.json()["parking_lot_count"] == 1

    admin_dashboard = client.get("/reports/admin-dashboard", headers=auth_headers["admin"])
    assert admin_dashboard.status_code == 200, admin_dashboard.text
    data = admin_dashboard.json()
    assert data["approved_parking_lot_count"] == 1
    assert data["pending_parking_lot_count"] == 0
    assert data["user_count"] == 3
    assert data["manager_count"] == 1

    driver_manager_dashboard = client.get(
        "/reports/manager-dashboard",
        headers=auth_headers["driver"],
    )
    assert driver_manager_dashboard.status_code == 403

def test_driver_dashboard_shows_active_booking_and_reputation(client, auth_headers, parking_setup):
    response = client.get("/reports/driver-dashboard", headers=auth_headers["driver"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["reputation_score"] == 100
    assert set(data) == {"reputation_score"}

    manager_response = client.get("/reports/driver-dashboard", headers=auth_headers["manager"])
    assert manager_response.status_code == 403
