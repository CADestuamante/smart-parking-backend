def test_manager_review_reminder_is_visible_to_admin_and_resolves_on_decision(client, auth_headers):
    created = client.post(
        "/parking/lots/",
        json={
            "name": "Pending Lot",
            "address": "3 Test Street",
            "district": "Hai Chau",
            "total_slots": 5,
        },
        headers=auth_headers["manager"],
    )
    assert created.status_code == 201, created.text
    lot_id = created.json()["id"]

    reminder = client.post(
        f"/parking/lots/{lot_id}/requests",
        json={"request_type": "REVIEW_REMINDER", "message": "Hồ sơ đã đầy đủ"},
        headers=auth_headers["manager"],
    )
    assert reminder.status_code == 201, reminder.text
    assert reminder.json()["status"] == "OPEN"
    assert client.post(
        f"/parking/lots/{lot_id}/requests",
        json={"request_type": "REVIEW_REMINDER"},
        headers=auth_headers["manager"],
    ).status_code == 409

    requests = client.get("/parking/lots/requests", headers=auth_headers["admin"])
    assert requests.status_code == 200
    assert next(item for item in requests.json() if item["id"] == reminder.json()["id"])["message"] == "Hồ sơ đã đầy đủ"
    manager_requests = client.get("/parking/lots/requests", headers=auth_headers["manager"])
    assert manager_requests.status_code == 200
    assert [item["id"] for item in manager_requests.json()] == [reminder.json()["id"]]

    manually_resolved = client.put(
        f"/parking/lots/requests/{reminder.json()['id']}/resolve",
        headers=auth_headers["admin"],
    )
    assert manually_resolved.status_code == 200, manually_resolved.text
    assert manually_resolved.json()["status"] == "RESOLVED"

    second_reminder = client.post(
        f"/parking/lots/{lot_id}/requests",
        json={"request_type": "REVIEW_REMINDER"},
        headers=auth_headers["manager"],
    )
    assert second_reminder.status_code == 201

    approved = client.put(f"/parking/lots/{lot_id}/approve", headers=auth_headers["admin"])
    assert approved.status_code == 200
    requests = client.get("/parking/lots/requests", headers=auth_headers["admin"])
    assert next(item for item in requests.json() if item["id"] == second_reminder.json()["id"])["status"] == "RESOLVED"


def test_manager_can_appeal_ban_and_unban_resolves_request(client, auth_headers, parking_setup):
    lot_id = parking_setup["id"]
    banned = client.put(
        f"/parking/lots/{lot_id}/ban",
        json={"is_banned": True},
        headers=auth_headers["admin"],
    )
    assert banned.status_code == 200

    appeal = client.post(
        f"/parking/lots/{lot_id}/requests",
        json={"request_type": "BAN_APPEAL", "message": "Đã khắc phục vi phạm"},
        headers=auth_headers["manager"],
    )
    assert appeal.status_code == 201, appeal.text
    assert appeal.json()["status"] == "OPEN"

    unbanned = client.put(
        f"/parking/lots/{lot_id}/ban",
        json={"is_banned": False},
        headers=auth_headers["admin"],
    )
    assert unbanned.status_code == 200
    requests = client.get("/parking/lots/requests", headers=auth_headers["admin"])
    assert next(item for item in requests.json() if item["id"] == appeal.json()["id"])["status"] == "RESOLVED"


def test_parking_crud_requires_admin(client, auth_headers):
    payload = {
        "name": "Admin Parking",
        "address": "2 Test Street",
        "district": "Hai Chau",
        "latitude": 16.07,
        "longitude": 108.22,
        "total_slots": 10,
    }

    forbidden = client.post("/parking/lots/", json=payload, headers=auth_headers["driver"])
    assert forbidden.status_code == 403

    created = client.post("/parking/lots/", json=payload, headers=auth_headers["admin"])
    assert created.status_code == 201
    lot = created.json()
    assert lot["name"] == "Admin Parking"

    approved = client.put(f"/parking/lots/{lot['id']}/approve", headers=auth_headers["admin"])
    assert approved.status_code == 200
    assert approved.json()["available_slots"] == 10

    updated = client.put(
        f"/parking/lots/{lot['id']}",
        json={**payload, "name": "Updated Parking"},
        headers=auth_headers["admin"],
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Parking"

    deleted = client.delete(f"/parking/lots/{lot['id']}", headers=auth_headers["admin"])
    assert deleted.status_code == 204


def test_parking_lot_rejects_coordinates_outside_da_nang(client, auth_headers):
    response = client.post(
        "/parking/lots/",
        json={
            "name": "Outside Parking",
            "address": "1 Far Street",
            "district": "Hai Chau",
            "latitude": 10.78,
            "longitude": 106.70,
            "total_slots": 5,
        },
        headers=auth_headers["admin"],
    )
    assert response.status_code == 422

def test_parking_lot_accepts_coordinates_in_expanded_map_area(client, auth_headers):
    response = client.post(
        "/parking/lots/",
        json={
            "name": "Expanded Map Parking",
            "address": "30 km outside previous map bounds",
            "district": "Expanded Area",
            "latitude": 15.65,
            "longitude": 107.65,
            "total_slots": 5,
        },
        headers=auth_headers["admin"],
    )
    assert response.status_code == 201, response.text

def test_admin_can_read_legacy_lot_outside_da_nang(client, auth_headers, db):
    from app.modules.parking.models import ParkingLot

    legacy_lot = ParkingLot(
        name="Legacy Lot",
        address="Old address",
        district="Legacy",
        latitude=10.78,
        longitude=106.70,
        total_slots=5,
        available_slots=5,
        status="REJECTED",
    )
    db.add(legacy_lot)
    db.commit()

    response = client.get("/parking/lots/manage", headers=auth_headers["admin"])
    assert response.status_code == 200, response.text
    assert any(lot["name"] == "Legacy Lot" for lot in response.json())


def test_parking_lot_tracks_available_slots(client, auth_headers, parking_setup):
    lot = parking_setup
    response = client.get(f"/parking/lots/{lot['id']}")
    assert response.status_code == 200
    assert response.json()["available_slots"] == 2

def test_parking_update_preserves_active_reservation_capacity(client, auth_headers, parking_setup):
    lot = parking_setup
    reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert reservation.status_code == 201, reservation.text

    updated = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "total_slots": 1},
        headers=auth_headers["admin"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["total_slots"] == 1
    assert updated.json()["available_slots"] == 0

    too_small = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "total_slots": 0},
        headers=auth_headers["admin"],
    )
    assert too_small.status_code == 409

def test_manager_changing_sensitive_lot_fields_requires_reapproval(client, auth_headers, parking_setup):
    lot = parking_setup
    cosmetic = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "name": "New Name", "hourly_rate": "18000.00"},
        headers=auth_headers["manager"],
    )
    assert cosmetic.status_code == 200, cosmetic.text
    assert cosmetic.json()["status"] == "APPROVED"

    reservation = client.post(
        "/reservations/",
        json={"parking_lot_id": lot["id"], "license_plate": "30A-12345", "guest_phone": "0900000001"},
        headers=auth_headers["driver"],
    )
    assert reservation.status_code == 201, reservation.text

    resized = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "total_slots": 5},
        headers=auth_headers["manager"],
    )
    assert resized.status_code == 200, resized.text
    assert resized.json()["status"] == "PENDING"
    assert client.get("/parking/lots/").json() == []

    blocked = client.post(
        "/reservations/",
        json={"parking_lot_id": lot["id"], "license_plate": "30A-54321", "guest_phone": "0900000001"},
        headers=auth_headers["driver"],
    )
    assert blocked.status_code == 400

    approved = client.put(f"/parking/lots/{lot['id']}/approve", headers=auth_headers["admin"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["available_slots"] == 4

    admin_edit = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "total_slots": 5, "address": "Admin Changed Street"},
        headers=auth_headers["admin"],
    )
    assert admin_edit.status_code == 200, admin_edit.text
    assert admin_edit.json()["status"] == "APPROVED"

def test_manager_can_update_lot_price_and_suspend_resume_business(client, auth_headers, parking_setup):
    lot = parking_setup
    updated = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "name": "Updated Lot Name", "hourly_rate": "17500.00"},
        headers=auth_headers["manager"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Updated Lot Name"
    assert float(updated.json()["hourly_rate"]) == 17500.0

    suspended = client.put(
        f"/parking/lots/{lot['id']}/operational",
        json={"is_operational": False},
        headers=auth_headers["manager"],
    )
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["is_operational"] is False
    assert client.get("/parking/lots/").json() == []

    managed = client.get("/parking/lots/manage", headers=auth_headers["manager"])
    assert managed.status_code == 200
    assert managed.json()[0]["is_operational"] is False

    online = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert online.status_code == 400

    walk_in = client.post(
        "/reservations/walk-in",
        json={"parking_lot_id": lot["id"], "license_plate": "30A-54321"},
        headers=auth_headers["manager"],
    )
    assert walk_in.status_code == 400

    resumed = client.put(
        f"/parking/lots/{lot['id']}/operational",
        json={"is_operational": True},
        headers=auth_headers["manager"],
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["is_operational"] is True
    assert len(client.get("/parking/lots/").json()) == 1

def test_admin_cannot_delete_parking_lot_with_reservation_history(client, auth_headers, parking_setup):
    lot = parking_setup
    reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert reservation.status_code == 201, reservation.text

    deleted = client.delete(f"/parking/lots/{lot['id']}", headers=auth_headers["admin"])
    assert deleted.status_code == 409

def test_admin_can_ban_and_unban_lot_and_manager_can_see_notice(client, auth_headers, parking_setup):
    lot = parking_setup
    existing_reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-11111",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert existing_reservation.status_code == 201, existing_reservation.text
    existing_check_in = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": existing_reservation.json()["booking_code"],
            "guest_phone": "0900000001",
            "license_plate": "30A-11111",
        },
        headers=auth_headers["manager"],
    )
    assert existing_check_in.status_code == 200

    forbidden = client.put(
        f"/parking/lots/{lot['id']}/ban",
        json={"is_banned": True},
        headers=auth_headers["driver"],
    )
    assert forbidden.status_code == 403

    banned = client.put(
        f"/parking/lots/{lot['id']}/ban",
        json={"is_banned": True},
        headers=auth_headers["admin"],
    )
    assert banned.status_code == 200, banned.text
    assert banned.json()["is_banned"] is True

    public_lots = client.get("/parking/lots/")
    assert public_lots.status_code == 200
    assert public_lots.json() == []
    hidden_detail = client.get(f"/parking/lots/{lot['id']}")
    assert hidden_detail.status_code == 404

    manager_lots = client.get("/parking/lots/manage", headers=auth_headers["manager"])
    assert manager_lots.status_code == 200
    assert any(item["id"] == lot["id"] and item["is_banned"] for item in manager_lots.json())

    online_reservation = client.post(
        "/reservations/",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000001",
        },
        headers=auth_headers["driver"],
    )
    assert online_reservation.status_code == 400

    walk_in = client.post(
        "/reservations/walk-in",
        json={"parking_lot_id": lot["id"], "license_plate": "30A-54321"},
        headers=auth_headers["manager"],
    )
    assert walk_in.status_code == 400

    quote = client.get(
        f"/reservations/{existing_reservation.json()['id']}/checkout-quote",
        headers=auth_headers["manager"],
    )
    assert quote.status_code == 200
    checked_out = client.put(
        f"/reservations/{existing_reservation.json()['id']}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=auth_headers["manager"],
    )
    assert checked_out.status_code == 200, checked_out.text
    assert checked_out.json()["status"] == "COMPLETED"

    unbanned = client.put(
        f"/parking/lots/{lot['id']}/ban",
        json={"is_banned": False},
        headers=auth_headers["admin"],
    )
    assert unbanned.status_code == 200
    assert unbanned.json()["is_banned"] is False
    assert len(client.get("/parking/lots/").json()) == 1

def test_parking_lots_can_be_filtered_by_district(client, auth_headers, parking_setup):
    thanh_khe = client.get("/parking/lots/?district=thanh khe")
    assert thanh_khe.status_code == 200
    assert len(thanh_khe.json()) == 1
    assert thanh_khe.json()[0]["district"] == "Thanh Khe"

    hai_chau = client.get("/parking/lots/?district=Hai Chau")
    assert hai_chau.status_code == 200
    assert hai_chau.json() == []


def test_manager_cannot_manage_another_managers_lot(client, auth_headers, other_manager_headers, parking_setup):
    lot = parking_setup
    listed = client.get("/parking/lots/manage", headers=other_manager_headers)
    assert listed.status_code == 200
    assert all(item["id"] != lot["id"] for item in listed.json())

    updated = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "name": "Unauthorized change"},
        headers=other_manager_headers,
    )
    assert updated.status_code == 404
    suspended = client.put(
        f"/parking/lots/{lot['id']}/operational",
        json={"is_operational": False},
        headers=other_manager_headers,
    )
    assert suspended.status_code == 404

    owner_lots = client.get("/parking/lots/manage", headers=auth_headers["manager"])
    owner_lot = next(item for item in owner_lots.json() if item["id"] == lot["id"])
    assert owner_lot["name"] == lot["name"]
    assert owner_lot["is_operational"] is True
