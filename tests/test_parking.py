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

def test_parking_lots_can_be_filtered_by_district(client, auth_headers, parking_setup):
    thanh_khe = client.get("/parking/lots/?district=thanh khe")
    assert thanh_khe.status_code == 200
    assert len(thanh_khe.json()) == 1
    assert thanh_khe.json()[0]["district"] == "Thanh Khe"

    hai_chau = client.get("/parking/lots/?district=Hai Chau")
    assert hai_chau.status_code == 200
    assert hai_chau.json() == []
