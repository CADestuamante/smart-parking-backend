from sqlalchemy.orm import Session
from app.modules.parking.models import ParkingLot
from app.modules.parking import schemas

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
        query = query.filter(ParkingLot.status == "APPROVED")
    if district:
        query = query.filter(ParkingLot.district.ilike(district.strip()))
    return query.offset(skip).limit(limit).all()

def get_parking_lot(db: Session, lot_id: int):
    return db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()

def update_parking_lot(db: Session, lot_id: int, lot_data: schemas.ParkingLotCreate, owner_id: int | None = None):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot or owner_id is not None and db_lot.owner_id != owner_id:
        return None
    for key, value in lot_data.model_dump(exclude={"status", "available_slots"}).items():
        setattr(db_lot, key, value)
    db.commit()
    db.refresh(db_lot)
    return db_lot

def delete_parking_lot(db: Session, lot_id: int):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    db.delete(db_lot)
    db.commit()
    return db_lot

def approve_parking_lot(db: Session, lot_id: int, approved: bool):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    db_lot.status = "APPROVED" if approved else "REJECTED"
    if approved:
        db_lot.available_slots = db_lot.total_slots
    db.commit()
    db.refresh(db_lot)
    return db_lot