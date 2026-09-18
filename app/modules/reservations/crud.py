from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.modules.reservations.models import Reservation
from app.modules.reservations import schemas
from app.modules.parking.models import ParkingSlot

def create_reservation(db: Session, reservation: schemas.ReservationCreate, price_per_hour: float):
    # 1. Tính tổng số giờ đỗ xe
    duration_seconds = (reservation.end_time - reservation.start_time).total_seconds()
    duration_hours = max(duration_seconds / 3600.0, 0)
    
    # 2. Tính tổng tiền
    calculated_total_price = round(duration_hours * price_per_hour, 2)

    # 3. Tạo đơn đặt chỗ
    db_reservation = Reservation(
        user_id=reservation.user_id,
        slot_id=reservation.slot_id,
        start_time=reservation.start_time,
        end_time=reservation.end_time,
        status="confirmed",
        total_price=calculated_total_price,
        created_at=datetime.now(timezone.utc)
    )
    db.add(db_reservation)

    # 4. Tự động cập nhật trạng thái ô đỗ sang "reserved"
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == reservation.slot_id).first()
    if slot:
        slot.status = "reserved"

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
    
    # Trả trạng thái ô đỗ về lại "available" khi xóa đơn đặt chỗ
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == db_res.slot_id).first()
    if slot:
        slot.status = "available"
        
    db.delete(db_res)
    db.commit()
    return db_res