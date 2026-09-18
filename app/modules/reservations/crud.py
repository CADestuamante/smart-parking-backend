from sqlalchemy.orm import Session
from datetime import datetime
from app.modules.reservations import models, schemas
from app.modules.parking.models import ParkingSlot

def check_slot_availability(db: Session, slot_id: int, start_time: datetime, end_time: datetime) -> bool:
    overlapping = db.query(models.Reservation).filter(
        models.Reservation.slot_id == slot_id,
        models.Reservation.status.in_(["CONFIRMED", "CHECKED_IN"]),
        models.Reservation.start_time < end_time,
        models.Reservation.end_time > start_time
    ).first()
    return overlapping is None

def create_reservation(db: Session, reservation: schemas.ReservationCreate, user_id: int):
    slot = (
        db.query(ParkingSlot)
        .filter(ParkingSlot.id == reservation.slot_id)
        .with_for_update()
        .first()
    )
    if not slot:
        raise ValueError("Không tìm thấy vị trí đỗ xe")
    if not check_slot_availability(db, reservation.slot_id, reservation.start_time, reservation.end_time):
        raise ValueError("Vị trí đỗ này đã có người đặt trong khoảng thời gian đã chọn")

    duration_seconds = (reservation.end_time - reservation.start_time).total_seconds()
    duration_hours = max(1.0, round(duration_seconds / 3600, 2))
    rate = reservation.hourly_rate if reservation.hourly_rate is not None else 20000.0
    total_price = round(duration_hours * float(rate), 2)

    db_reservation = models.Reservation(
        user_id=user_id,
        slot_id=reservation.slot_id,
        start_time=reservation.start_time,
        end_time=reservation.end_time,
        total_price=total_price,
        status="CONFIRMED"
    )
    db.add(db_reservation)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(db_reservation)
    return db_reservation

def get_user_reservations(db: Session, user_id: int):
    return (
        db.query(models.Reservation)
        .filter(models.Reservation.user_id == user_id)
        .order_by(models.Reservation.created_at.desc())
        .all()
    )

def get_reservation_by_id(db: Session, reservation_id: int):
    return db.query(models.Reservation).filter(models.Reservation.id == reservation_id).first()

def check_in(db: Session, reservation_id: int, user_id: int):
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.user_id == user_id
    ).first()
    if not db_res or db_res.status != "CONFIRMED":
        return None
    db_res.status = "CHECKED_IN"
    db.commit()
    db.refresh(db_res)
    return db_res

def check_out(db: Session, reservation_id: int, user_id: int):
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.user_id == user_id
    ).first()
    if not db_res or db_res.status != "CHECKED_IN":
        return None
    db_res.status = "COMPLETED"
    db.commit()
    db.refresh(db_res)
    return db_res

def cancel_reservation(db: Session, reservation_id: int, user_id: int):
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.user_id == user_id
    ).first()
    if not db_res or db_res.status != "CONFIRMED":
        return None
    db_res.status = "CANCELLED"
    db.commit()
    db.refresh(db_res)
    return db_res