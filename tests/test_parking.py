def test_parking_crud_requires_admin(client, auth_headers):
    payload = {
        "name": "Admin Parking",
        "address": "2 Test Street",
        "latitude": 10.78,
        "longitude": 106.70,
        "total_slots": 10,
    }

    forbidden = client.post("/parking/lots/", json=payload, headers=auth_headers["driver"])
    assert forbidden.status_code == 403

    created = client.post("/parking/lots/", json=payload, headers=auth_headers["admin"])
    assert created.status_code == 201
    lot = created.json()
    assert lot["name"] == "Admin Parking"

    updated = client.put(
        f"/parking/lots/{lot['id']}",
        json={**payload, "name": "Updated Parking"},
        headers=auth_headers["admin"],
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Parking"

    deleted = client.delete(f"/parking/lots/{lot['id']}", headers=auth_headers["admin"])
    assert deleted.status_code == 204


def test_slot_crud_and_filter(client, auth_headers, parking_setup):
    lot, slot = parking_setup

    response = client.get(f"/parking/slots/?lot_id={lot['id']}")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["parking_lot_id"] == lot["id"]
    assert response.json()[0]["is_available"] is True

    updated = client.put(
        f"/parking/slots/{slot['id']}",
        json={
            "parking_lot_id": lot["id"],
            "slot_number": "A02",
            "price_per_hour": 25000,
            "is_available": False,
        },
        headers=auth_headers["admin"],
    )
    assert updated.status_code == 200
    assert updated.json()["slot_number"] == "A02"
    assert updated.json()["is_available"] is False


def test_slot_requires_existing_lot(client, auth_headers):
    response = client.post(
        "/parking/slots/",
        json={
            "parking_lot_id": 99999,
            "slot_number": "Z99",
            "price_per_hour": 20000,
            "is_available": True,
        },
        headers=auth_headers["admin"],
    )
    assert response.status_code == 404
