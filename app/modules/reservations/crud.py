from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.modules.reservations.models import Reservation
from app.modules.reservations import schemas

def create_reservation(db: Session, reservation: schemas.ReservationCreate):
    db_reservation = Reservation(
        user_id=reservation.user_id,
        slot_id=reservation.slot_id,
        start_time=reservation.start_time,
        end_time=reservation.end_time,
        status="confirmed",
        total_price=0.0,
        created_at=datetime.now(timezone.utc)
    )
    db.add(db_reservation)
    db.commit()
    db.refresh(db_reservation)
    return db_reservation

def get_reservations(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Reservation).offset(skip).limit(limit).all()

def get_reservation(db: Session, reservation_id: int):
    return db.query(Reservation).filter(Reservation.id == reservation_id).first()

def update_reservation(db: Session, reservation_id: int, reservation_data: schemas.ReservationCreate):
    db_res = get_reservation(db, reservation_id)
    if not db_res:
        return None
    for key, value in reservation_data.model_dump().items():
        setattr(db_res, key, value)
    db.commit()
    db.refresh(db_res)
    return db_res

def delete_reservation(db: Session, reservation_id: int):
    db_res = get_reservation(db, reservation_id)
    if not db_res:
        return None
    db.delete(db_res)
    db.commit()
    return db_res