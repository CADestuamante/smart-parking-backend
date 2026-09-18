from datetime import datetime, timedelta, timezone


def reservation_payload(slot_id, start=None, end=None):
    start = start or datetime.now(timezone.utc) + timedelta(hours=1)
    end = end or start + timedelta(hours=2)
    return {
        "slot_id": slot_id,
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "hourly_rate": "20000.00",
    }


def test_create_and_list_my_reservation(client, auth_headers, parking_setup):
    _, slot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(slot["id"]),
        headers=auth_headers["driver"],
    )

    assert created.status_code == 201, created.text
    reservation = created.json()
    assert reservation["slot_id"] == slot["id"]
    assert reservation["status"] == "CONFIRMED"
    assert reservation["total_price"] == 40000.0

    listed = client.get("/reservations/me", headers=auth_headers["driver"])
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_overlapping_reservation_is_rejected(client, auth_headers, parking_setup):
    _, slot = parking_setup
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    first = client.post(
        "/reservations/",
        json=reservation_payload(slot["id"], start, start + timedelta(hours=2)),
        headers=auth_headers["driver"],
    )
    assert first.status_code == 201

    second = client.post(
        "/reservations/",
        json=reservation_payload(slot["id"], start + timedelta(hours=1), start + timedelta(hours=3)),
        headers=auth_headers["driver"],
    )
    assert second.status_code == 400
    assert "đã có người đặt" in second.json()["detail"]


def test_reservation_requires_timezone_and_valid_interval(client, auth_headers, parking_setup):
    _, slot = parking_setup
    no_timezone = client.post(
        "/reservations/",
        json={
            "slot_id": slot["id"],
            "start_time": "2030-01-01T10:00:00",
            "end_time": "2030-01-01T11:00:00",
            "hourly_rate": 20000,
        },
        headers=auth_headers["driver"],
    )
    assert no_timezone.status_code == 400

    invalid_interval = client.post(
        "/reservations/",
        json=reservation_payload(
            slot["id"],
            datetime(2030, 1, 1, 12, tzinfo=timezone.utc),
            datetime(2030, 1, 1, 11, tzinfo=timezone.utc),
        ),
        headers=auth_headers["driver"],
    )
    assert invalid_interval.status_code == 400


def test_reservation_lifecycle(client, auth_headers, parking_setup):
    _, slot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(slot["id"]),
        headers=auth_headers["driver"],
    )
    reservation_id = created.json()["id"]

    checked_in = client.put(
        f"/reservations/{reservation_id}/check-in",
        headers=auth_headers["driver"],
    )
    assert checked_in.status_code == 200
    assert checked_in.json()["status"] == "CHECKED_IN"

    checked_out = client.put(
        f"/reservations/{reservation_id}/check-out",
        headers=auth_headers["driver"],
    )
    assert checked_out.status_code == 200
    assert checked_out.json()["status"] == "COMPLETED"


def test_user_cannot_read_another_users_reservation(client, auth_headers, parking_setup):
    _, slot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(slot["id"]),
        headers=auth_headers["driver"],
    )
    reservation_id = created.json()["id"]

    response = client.get(
        f"/reservations/{reservation_id}",
        headers=auth_headers["admin"],
    )
    assert response.status_code == 404
