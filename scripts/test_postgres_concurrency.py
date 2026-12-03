"""Run against configured PostgreSQL using a temporary, isolated schema.

The database user needs CREATE permission. The script drops only its own schema.
Run on a test database when possible; an interrupted process may leave a schema.
"""

import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings


def main() -> None:
    url = make_url(settings.DATABASE_URL)
    if url.get_backend_name() != "postgresql":
        raise SystemExit("DATABASE_URL must point to PostgreSQL.")

    schema = f"concurrency_test_{uuid4().hex}"
    admin_engine = create_engine(url)
    schema_created = False
    app_engine = None

    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        schema_created = True

        options = url.query.get("options", "")
        if not isinstance(options, str):
            raise ValueError("Multiple PostgreSQL options parameters are not supported.")
        isolated_url = url.update_query_dict({
            "options": f"{options} -c search_path={schema} -c lock_timeout=15000".strip(),
        })
        settings.DATABASE_URL_OVERRIDE = isolated_url.render_as_string(hide_password=False)
        settings.AUTO_CREATE_TABLES = False
        os.environ["TESTING"] = "true"

        from fastapi.testclient import TestClient
        from app.core.database import Base, SessionLocal, engine
        from app.core.security import create_access_token
        from app.modules.parking.models import ParkingLot
        from app.modules.reservations.models import Reservation
        from app.modules.users.models import User
        from main import app

        app_engine = engine
        with engine.connect() as connection:
            if connection.execute(text("SELECT current_schema()")).scalar_one() != schema:
                raise RuntimeError("The test connection did not select the isolated schema.")
        Base.metadata.create_all(bind=engine)

        with SessionLocal() as db:
            drivers = [
                User(full_name=f"Test Driver {i}", email=f"driver{i}@example.test",
                     hashed_password="not-used", role="DRIVER")
                for i in (1, 2)
            ]
            lot = ParkingLot(
                name="Concurrency test",
                address="Test address",
                district="Hai Chau",
                total_slots=1,
                available_slots=1,
                status="APPROVED",
                hourly_rate=20000,
            )
            db.add_all([*drivers, lot])
            db.commit()
            lot_id = lot.id
            tokens = [create_access_token({"sub": driver.email}) for driver in drivers]

        lock_barrier_passed = threading.Event()
        before_lock = threading.Barrier(2, action=lock_barrier_passed.set, timeout=20)

        def synchronize_lot_lock(conn, cursor, statement, parameters, context, executemany):
            if (
                "FROM parking_lots" in statement
                and "FOR UPDATE" in statement
            ):
                before_lock.wait()

        event.listen(engine, "before_cursor_execute", synchronize_lot_lock)

        def book(index: int):
            with TestClient(app) as client:
                response = client.post(
                    "/reservations/",
                    headers={"Authorization": f"Bearer {tokens[index]}"},
                    json={
                        "parking_lot_id": lot_id,
                        "license_plate": f"TEST-{index + 1}",
                        "guest_phone": f"090000000{index + 1}",
                    },
                )
                return response.status_code, response.json()

        try:
            with ThreadPoolExecutor(max_workers=2, thread_name_prefix="booking-test") as executor:
                futures = [executor.submit(book, index) for index in range(2)]
                results = [future.result() for future in futures]
        finally:
            event.remove(engine, "before_cursor_execute", synchronize_lot_lock)

        with SessionLocal() as db:
            available_slots = db.get(ParkingLot, lot_id).available_slots
            reservation_count = db.scalar(select(func.count()).select_from(Reservation))

        statuses = sorted(status for status, _ in results)
        print(f"HTTP statuses: {statuses}")
        print(f"available_slots: {available_slots}")
        print(f"Reservation count: {reservation_count}")
        failure_details = [body.get("detail", "") for status, body in results if status == 400]
        for detail in failure_details:
            print(f"HTTP 400 detail: {json.dumps(detail, ensure_ascii=True)}")
        if (
            statuses != [201, 400]
            or available_slots != 0
            or reservation_count != 1
            or not lock_barrier_passed.is_set()
            or len(failure_details) != 1
            or "hết chỗ" not in failure_details[0]
        ):
            raise RuntimeError("Concurrency test failed: unexpected response or database state.")
        print("PASS: one booking succeeded and the other was rejected because the lot is full.")
    finally:
        if app_engine is not None:
            app_engine.dispose()
        try:
            if schema_created:
                with admin_engine.begin() as connection:
                    connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
                print("Isolated test schema removed.")
        finally:
            admin_engine.dispose()


if __name__ == "__main__":
    main()
