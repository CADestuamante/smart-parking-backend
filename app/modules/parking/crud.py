from sqlalchemy.orm import Session
from app.modules.parking.models import ParkingLot, ParkingSlot
from app.modules.parking import schemas

# --- PARKING LOT CRUD ---
def create_parking_lot(db: Session, lot: schemas.ParkingLotCreate):
    db_lot = ParkingLot(**lot.model_dump())
    db.add(db_lot)
    db.commit()
    db.refresh(db_lot)
    return db_lot

def get_parking_lots(db: Session, skip: int = 0, limit: int = 100):
    return db.query(ParkingLot).offset(skip).limit(limit).all()

def get_parking_lot(db: Session, lot_id: int):
    return db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()

def update_parking_lot(db: Session, lot_id: int, lot_data: schemas.ParkingLotCreate):
    db_lot = get_parking_lot(db, lot_id)
    if not db_lot:
        return None
    for key, value in lot_data.model_dump().items():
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


# --- PARKING SLOT CRUD ---
def create_parking_slot(db: Session, slot: schemas.ParkingSlotCreate):
    db_slot = ParkingSlot(**slot.model_dump())
    db.add(db_slot)
    db.commit()
    db.refresh(db_slot)
    return db_slot

def get_parking_slots(db: Session, lot_id: int = None, skip: int = 0, limit: int = 100):
    query = db.query(ParkingSlot)
    if lot_id:
        query = query.filter(ParkingSlot.parking_lot_id == lot_id)
    return query.offset(skip).limit(limit).all()

def get_parking_slot(db: Session, slot_id: int):
    return db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()

def update_parking_slot(db: Session, slot_id: int, slot_data: schemas.ParkingSlotCreate):
    db_slot = get_parking_slot(db, slot_id)
    if not db_slot:
        return None
    for key, value in slot_data.model_dump().items():
        setattr(db_slot, key, value)
    db.commit()
    db.refresh(db_slot)
    return db_slot

def delete_parking_slot(db: Session, slot_id: int):
    db_slot = get_parking_slot(db, slot_id)
    if not db_slot:
        return None
    db.delete(db_slot)
    db.commit()
    return db_slot