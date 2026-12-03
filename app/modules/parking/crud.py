from sqlalchemy.orm import Session
from app.modules.parking.models import ParkingLot
from app.modules.parking import schemas

REVIEW_REQUIRED_FIELDS = ("address", "district", "latitude", "longitude", "total_slots")

def count_active_reservations(db: Session, lot_id: int) -> int:
    from app.modules.reservations.models import Reservation
    return db.query(Reservation).filter(
        Reservation.parking_lot_id == lot_id,
        Reservation.status.in_(["HOLDING", "CHECKED_IN"]),
    ).count()

# --- PARKING LOT CRUD ---
def create_parking_lot(db: Session, lot: schemas.ParkingLotCreate, owner_id: int | None = None):
    lot_data = lot.model_dump()
    lot_data.update(status="PENDING", available_slots=0, owner_id=owner_id)
    db_lot = ParkingLot(**lot_data)
    db.add(db_lot)
    db.commit()
    db.refresh(db_lot)
    return db_lot

def get_parking_lots(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    district: str | None = None,
    approved_only: bool = True,
):
    query = db.query(ParkingLot)
    if approved_only:
        query = query.filter(
            ParkingLot.status == "APPROVED",
            ParkingLot.is_banned.is_(False),
            ParkingLot.is_operational.is_(True),
        )
    if district:
        query = query.filter(ParkingLot.district.ilike(district.strip()))
    return query.offset(skip).limit(limit).all()

def get_parking_lot(db: Session, lot_id: int):
    return db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()

def update_parking_lot(db: Session, lot_id: int, lot_data: schemas.ParkingLotCreate, owner_id: int | None = None):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot or owner_id is not None and db_lot.owner_id != owner_id:
        return None
    active_reservations = count_active_reservations(db, lot_id)
    if lot_data.total_slots < active_reservations:
        raise ValueError("Tổng số chỗ không thể nhỏ hơn số xe đang giữ chỗ hoặc đang đỗ")
    needs_review = (
        owner_id is not None
        and db_lot.status == "APPROVED"
        and any(getattr(db_lot, field) != getattr(lot_data, field) for field in REVIEW_REQUIRED_FIELDS)
    )
    for key, value in lot_data.model_dump(exclude={"status", "available_slots"}).items():
        setattr(db_lot, key, value)
    db_lot.available_slots = lot_data.total_slots - active_reservations
    if needs_review:
        db_lot.status = "PENDING"
    db.commit()
    db.refresh(db_lot)
    return db_lot

def delete_parking_lot(db: Session, lot_id: int):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    from app.modules.reservations.models import Reservation
    if db.query(Reservation.id).filter(Reservation.parking_lot_id == lot_id).first():
        raise ValueError("Bãi đã có lịch sử đặt chỗ, không thể xóa để bảo toàn dữ liệu")
    db.delete(db_lot)
    db.commit()
    return db_lot

def approve_parking_lot(db: Session, lot_id: int, approved: bool):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    db_lot.status = "APPROVED" if approved else "REJECTED"
    if approved:
        db_lot.available_slots = max(0, db_lot.total_slots - count_active_reservations(db, lot_id))
    db.commit()
    db.refresh(db_lot)
    return db_lot

def set_parking_lot_banned(db: Session, lot_id: int, is_banned: bool):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    db_lot.is_banned = is_banned
    db.commit()
    db.refresh(db_lot)
    return db_lot

def set_parking_lot_operational(
    db: Session,
    lot_id: int,
    is_operational: bool,
    owner_id: int | None = None,
):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot or owner_id is not None and db_lot.owner_id != owner_id:
        return None
    db_lot.is_operational = is_operational
    db.commit()
    db.refresh(db_lot)
    return db_lot