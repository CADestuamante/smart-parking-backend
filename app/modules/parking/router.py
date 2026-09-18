from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.modules.users.models import User
from app.modules.users.router import require_admin
from app.modules.parking import crud, schemas

router = APIRouter(prefix="/parking", tags=["Parking"])

# --- ENDPOINTS BÃI ĐỖ XE (LOTS) ---
@router.post("/lots/", response_model=schemas.ParkingLotResponse, status_code=status.HTTP_201_CREATED)
def create_lot(lot: schemas.ParkingLotCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return crud.create_parking_lot(db=db, lot=lot)

@router.get("/lots/", response_model=List[schemas.ParkingLotResponse])
def read_lots(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_parking_lots(db=db, skip=skip, limit=limit)

@router.get("/lots/{lot_id}", response_model=schemas.ParkingLotResponse)
def read_lot(lot_id: int, db: Session = Depends(get_db)):
    db_lot = crud.get_parking_lot(db=db, lot_id=lot_id)
    if not db_lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    return db_lot

@router.put("/lots/{lot_id}", response_model=schemas.ParkingLotResponse)
def update_lot(lot_id: int, lot: schemas.ParkingLotCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    updated_lot = crud.update_parking_lot(db=db, lot_id=lot_id, lot_data=lot)
    if not updated_lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe để cập nhật")
    return updated_lot

@router.delete("/lots/{lot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lot(lot_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    deleted = crud.delete_parking_lot(db=db, lot_id=lot_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe để xóa")
    return None


# --- ENDPOINTS VỊ TRÍ ĐỖ (SLOTS) ---
@router.post("/slots/", response_model=schemas.ParkingSlotResponse, status_code=status.HTTP_201_CREATED)
def create_slot(slot: schemas.ParkingSlotCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    db_lot = crud.get_parking_lot(db=db, lot_id=slot.parking_lot_id)
    if not db_lot:
        raise HTTPException(status_code=404, detail="Bãi đỗ xe (lot_id) không tồn tại")
    return crud.create_parking_slot(db=db, slot=slot)

@router.get("/slots/", response_model=List[schemas.ParkingSlotResponse])
def read_slots(lot_id: Optional[int] = None, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_parking_slots(db=db, lot_id=lot_id, skip=skip, limit=limit)

@router.get("/slots/{slot_id}", response_model=schemas.ParkingSlotResponse)
def read_slot(slot_id: int, db: Session = Depends(get_db)):
    db_slot = crud.get_parking_slot(db=db, slot_id=slot_id)
    if not db_slot:
        raise HTTPException(status_code=404, detail="Không tìm thấy vị trí đỗ xe")
    return db_slot

@router.put("/slots/{slot_id}", response_model=schemas.ParkingSlotResponse)
def update_slot(slot_id: int, slot: schemas.ParkingSlotCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    updated_slot = crud.update_parking_slot(db=db, slot_id=slot_id, slot_data=slot)
    if not updated_slot:
        raise HTTPException(status_code=404, detail="Không tìm thấy vị trí đỗ xe để cập nhật")
    return updated_slot

@router.delete("/slots/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_slot(slot_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    deleted = crud.delete_parking_slot(db=db, slot_id=slot_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy vị trí đỗ xe để xóa")
    return None