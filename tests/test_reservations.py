from datetime import datetime, timedelta, timezone


def reservation_payload(parking_lot_id):
    return {
        "parking_lot_id": parking_lot_id,
        "license_plate": "30A-12345",
        "guest_phone": "0900000001",
    }


def test_create_and_list_my_reservation(client, auth_headers, parking_setup):
    lot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )

    assert created.status_code == 201, created.text
    reservation = created.json()
    assert reservation["parking_lot_id"] == lot["id"]
    assert reservation["status"] == "HOLDING"
    assert len(reservation["booking_code"]) == 4
    assert reservation["total_price"] == 20000.0
    assert reservation["parking_lot_name"] == lot["name"]

    listed = client.get("/reservations/me", headers=auth_headers["driver"])
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["parking_lot_name"] == lot["name"]

def test_reservation_keeps_hourly_rate_snapshot_after_lot_price_changes(client, auth_headers, parking_setup):
    lot = parking_setup
    price_update = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "hourly_rate": "15000.00"},
        headers=auth_headers["manager"],
    )
    assert price_update.status_code == 200, price_update.text

    first = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert first.status_code == 201, first.text
    assert first.json()["total_price"] == 15000.0

    price_update = client.put(
        f"/parking/lots/{lot['id']}",
        json={**lot, "hourly_rate": "25000.00"},
        headers=auth_headers["manager"],
    )
    assert price_update.status_code == 200, price_update.text

    old_reservation = client.get(
        f"/reservations/{first.json()['id']}",
        headers=auth_headers["driver"],
    )
    assert old_reservation.status_code == 200
    assert old_reservation.json()["total_price"] == 15000.0

    second = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert second.status_code == 201, second.text
    assert second.json()["total_price"] == 25000.0

def test_reservations_use_aggregate_parking_capacity(client, auth_headers, parking_setup):
    lot = parking_setup
    limited_lot = {
        **lot,
        "total_slots": 1,
        "available_slots": 1,
    }
    updated_lot = client.put(
        f"/parking/lots/{lot['id']}",
        json=limited_lot,
        headers=auth_headers["admin"],
    )
    assert updated_lot.status_code == 200
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    first = client.post("/reservations/", json=reservation_payload(lot["id"]), headers=auth_headers["driver"])
    assert first.status_code == 201

    second = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert second.status_code == 400
    assert "hết chỗ" in second.json()["detail"]


def test_reservation_time_is_set_by_server(client, auth_headers, parking_setup):
    lot = parking_setup
    response = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert response.status_code == 201, response.text
    reservation = response.json()
    assert reservation["start_time"] == reservation["end_time"]


def test_checkout_calculates_payment_from_actual_duration(client, auth_headers, parking_setup, monkeypatch):
    from app.modules.reservations import crud

    booking_time = datetime.now(timezone.utc) - timedelta(hours=2, minutes=30)
    clock = {"now": booking_time}

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            value = clock["now"]
            return value if tz else value.replace(tzinfo=None)

    monkeypatch.setattr(crud, "datetime", FrozenDateTime)
    created = client.post(
        "/reservations/",
        json=reservation_payload(parking_setup["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    reservation_id = created.json()["id"]

    checked_in = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": created.json()["booking_code"],
            "guest_phone": "0900000001",
            "license_plate": "30A-12345",
        },
        headers=auth_headers["manager"],
    )
    assert checked_in.status_code == 200

    clock["now"] = booking_time + timedelta(hours=2, minutes=30)
    quote = client.get(
        f"/reservations/{reservation_id}/checkout-quote",
        headers=auth_headers["manager"],
    )
    assert quote.status_code == 200, quote.text
    assert quote.json()["amount"] == 50000.0

    checked_out = client.put(
        f"/reservations/{reservation_id}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=auth_headers["manager"],
    )
    assert checked_out.status_code == 200, checked_out.text
    assert checked_out.json()["total_price"] == 50000.0

    payment = client.get(f"/reservations/{reservation_id}/payment", headers=auth_headers["manager"])
    assert payment.status_code == 200
    assert payment.json()["amount"] == 50000.0


def test_reservation_lifecycle(client, auth_headers, parking_setup):
    lot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    reservation_id = created.json()["id"]

    checked_in = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": created.json()["booking_code"],
            "guest_phone": "0900000001",
            "license_plate": "30A-12345",
        },
        headers=auth_headers["manager"],
    )
    assert checked_in.status_code == 200
    assert checked_in.json()["status"] == "CHECKED_IN"

    quote = client.get(
        f"/reservations/{reservation_id}/checkout-quote",
        headers=auth_headers["manager"],
    )
    assert quote.status_code == 200, quote.text

    checked_out = client.put(
        f"/reservations/{reservation_id}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=auth_headers["manager"],
    )
    assert checked_out.status_code == 200
    assert checked_out.json()["status"] == "COMPLETED"

    profile = client.get("/users/me", headers=auth_headers["driver"])
    assert profile.status_code == 200
    assert profile.json()["reputation_score"] == 100

def test_successful_checkout_rewards_driver(client, db, auth_headers, parking_setup):
    from app.modules.users.models import User

    driver = db.query(User).filter(User.email == "driver@example.com").one()
    driver.reputation_score = 80
    db.commit()
    created = client.post(
        "/reservations/",
        json=reservation_payload(parking_setup["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    checked_in = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": created.json()["booking_code"],
            "guest_phone": "0900000001",
            "license_plate": "30A-12345",
        },
        headers=auth_headers["manager"],
    )
    assert checked_in.status_code == 200
    quote = client.get(
        f"/reservations/{created.json()['id']}/checkout-quote",
        headers=auth_headers["manager"],
    )
    assert quote.status_code == 200
    checked_out = client.put(
        f"/reservations/{created.json()['id']}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=auth_headers["manager"],
    )
    assert checked_out.status_code == 200
    profile = client.get("/users/me", headers=auth_headers["driver"])
    assert profile.json()["reputation_score"] == 90
    history = client.get("/users/me/reputation-history", headers=auth_headers["driver"])
    assert history.status_code == 200
    assert history.json()["reputation_score"] == 90
    assert history.json()["entries"][0]["points_delta"] == 10
    assert history.json()["entries"][0]["reason"] == "Hoàn tất gửi xe và checkout"

def test_online_check_in_rejects_wrong_license_plate(client, auth_headers, parking_setup):
    created = client.post(
        "/reservations/",
        json=reservation_payload(parking_setup["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    response = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": created.json()["booking_code"],
            "guest_phone": "0900000001",
            "license_plate": "51B-99999",
        },
        headers=auth_headers["manager"],
    )
    assert response.status_code == 400


def test_user_cannot_read_another_users_reservation(client, auth_headers, parking_setup):
    lot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    reservation_id = created.json()["id"]

    response = client.get(
        f"/reservations/{reservation_id}",
        headers=auth_headers["admin"],
    )
    assert response.status_code == 404

def test_manager_can_create_walk_in_and_checkout(client, auth_headers, parking_setup):
    lot = parking_setup
    created = client.post(
        "/reservations/walk-in",
        json={
            "parking_lot_id": lot["id"],
            "license_plate": "30A-12345",
            "guest_phone": "0900000099",
        },
        headers=auth_headers["manager"],
    )
    assert created.status_code == 201, created.text
    reservation = created.json()
    assert len(reservation["booking_code"]) == 4
    assert reservation["booking_type"] == "WALK_IN"
    assert reservation["status"] == "CHECKED_IN"

    quote = client.get(
        f"/reservations/{reservation['id']}/checkout-quote",
        headers=auth_headers["manager"],
    )
    assert quote.status_code == 200, quote.text

    checked_out = client.put(
        f"/reservations/{reservation['id']}/check-out",
        json={
            "payment_method": "BANK_TRANSFER",
            "amount": quote.json()["amount"],
        },
        headers=auth_headers["manager"],
    )
    assert checked_out.status_code == 200, checked_out.text
    assert checked_out.json()["status"] == "COMPLETED"
    assert checked_out.json()["payment_method"] == "BANK_TRANSFER"

    payment = client.get(
        f"/reservations/{reservation['id']}/payment",
        headers=auth_headers["manager"],
    )
    assert payment.status_code == 200, payment.text
    assert payment.json()["amount"] == 20000.0
    assert payment.json()["payment_method"] == "BANK_TRANSFER"
    assert "transaction_reference" not in payment.json()

def test_manager_can_list_and_update_owned_reservations(client, auth_headers, parking_setup):
    lot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    reservation_id = created.json()["id"]

    listed = client.get(
        f"/reservations/manage?parking_lot_id={lot['id']}&status=HOLDING",
        headers=auth_headers["manager"],
    )
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [reservation_id]

    updated = client.patch(
        f"/reservations/{reservation_id}/manage",
        json={"license_plate": "51B-99999"},
        headers=auth_headers["manager"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["license_plate"] == "51B-99999"

    forbidden = client.get("/reservations/manage", headers=auth_headers["driver"])
    assert forbidden.status_code == 403

def test_expired_holding_releases_slot_and_reduces_reputation(
    client,
    db,
    auth_headers,
    parking_setup,
):
    from app.modules.reservations.models import Reservation

    lot = parking_setup
    created = client.post(
        "/reservations/",
        json=reservation_payload(lot["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    reservation = db.query(Reservation).filter(Reservation.id == created.json()["id"]).one()
    reservation.created_at = datetime.now(timezone.utc) - timedelta(minutes=16)
    db.commit()

    listed = client.get("/reservations/me", headers=auth_headers["driver"])
    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "EXPIRED"

    lot_after = client.get(f"/parking/lots/{lot['id']}")
    assert lot_after.json()["available_slots"] == lot["total_slots"]
    profile = client.get("/users/me", headers=auth_headers["driver"])
    assert profile.json()["reputation_score"] == 80
    history = client.get("/users/me/reputation-history", headers=auth_headers["driver"])
    assert history.status_code == 200
    assert history.json()["entries"][0]["points_delta"] == -20
    assert history.json()["entries"][0]["reason"] == "Không check-in trong thời gian giữ chỗ"

def test_driver_below_60_reputation_cannot_book_online(client, db, auth_headers, parking_setup):
    from app.modules.users.models import User

    driver = db.query(User).filter(User.email == "driver@example.com").one()
    driver.reputation_score = 59
    db.commit()
    response = client.post(
        "/reservations/",
        json=reservation_payload(parking_setup["id"]),
        headers=auth_headers["driver"],
    )
    assert response.status_code == 403
    assert "dưới 60" in response.json()["detail"]


def test_manager_cannot_access_or_operate_on_another_managers_reservation(
    client, auth_headers, other_manager_headers, parking_setup,
):
    created = client.post(
        "/reservations/",
        json=reservation_payload(parking_setup["id"]),
        headers=auth_headers["driver"],
    )
    assert created.status_code == 201, created.text
    reservation = created.json()
    reservation_id = reservation["id"]

    listed = client.get("/reservations/manage", headers=other_manager_headers)
    assert listed.status_code == 200
    assert all(item["id"] != reservation_id for item in listed.json())
    updated = client.patch(
        f"/reservations/{reservation_id}/manage",
        json={"license_plate": "UNAUTHORIZED"},
        headers=other_manager_headers,
    )
    assert updated.status_code == 404
    checked_in = client.put(
        f"/reservations/{reservation_id}/check-in", headers=other_manager_headers,
    )
    assert checked_in.status_code == 400
    gate_check_in = client.post(
        "/reservations/gate-check-in",
        json={
            "booking_code": reservation["booking_code"],
            "guest_phone": reservation["guest_phone"],
            "license_plate": reservation["license_plate"],
        },
        headers=other_manager_headers,
    )
    assert gate_check_in.status_code == 400
    walk_in = client.post(
        "/reservations/walk-in",
        json={"parking_lot_id": parking_setup["id"], "license_plate": "OTHER-1"},
        headers=other_manager_headers,
    )
    assert walk_in.status_code == 400

    owner_check_in = client.put(
        f"/reservations/{reservation_id}/check-in", headers=auth_headers["manager"],
    )
    assert owner_check_in.status_code == 200
    assert owner_check_in.json()["license_plate"] == reservation["license_plate"]
    quote = client.get(
        f"/reservations/{reservation_id}/checkout-quote", headers=auth_headers["manager"],
    )
    assert quote.status_code == 200
    other_quote = client.get(
        f"/reservations/{reservation_id}/checkout-quote", headers=other_manager_headers,
    )
    assert other_quote.status_code == 404
    checkout = client.put(
        f"/reservations/{reservation_id}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=other_manager_headers,
    )
    assert checkout.status_code == 400

    owner_checkout = client.put(
        f"/reservations/{reservation_id}/check-out",
        json={"payment_method": "CASH", "amount": quote.json()["amount"]},
        headers=auth_headers["manager"],
    )
    assert owner_checkout.status_code == 200
    other_payment = client.get(
        f"/reservations/{reservation_id}/payment", headers=other_manager_headers,
    )
    assert other_payment.status_code == 404
    owner_payment = client.get(
        f"/reservations/{reservation_id}/payment", headers=auth_headers["manager"],
    )
    assert owner_payment.status_code == 200
