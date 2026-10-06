def test_parking_crud_requires_admin(client, auth_headers):
    payload = {
        "name": "Admin Parking",
        "address": "2 Test Street",
        "district": "Hai Chau",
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


def test_parking_lot_tracks_available_slots(client, auth_headers, parking_setup):
    lot = parking_setup
    response = client.get(f"/parking/lots/{lot['id']}")
    assert response.status_code == 200
    assert response.json()["available_slots"] == 2

def test_parking_lots_can_be_filtered_by_district(client, auth_headers, parking_setup):
    thanh_khe = client.get("/parking/lots/?district=thanh khe")
    assert thanh_khe.status_code == 200
    assert len(thanh_khe.json()) == 1
    assert thanh_khe.json()[0]["district"] == "Thanh Khe"

    hai_chau = client.get("/parking/lots/?district=Hai Chau")
    assert hai_chau.status_code == 200
    assert hai_chau.json() == []
