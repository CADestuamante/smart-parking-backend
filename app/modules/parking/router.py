from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.modules.users.models import User
from app.modules.users.router import get_current_user, require_admin, require_manager
from app.modules.parking import crud, schemas
from app.modules.audit.crud import record_audit

router = APIRouter(prefix="/parking", tags=["Parking"])

# --- ENDPOINTS BÃI ĐỖ XE (LOTS) ---
@router.post("/lots/", response_model=schemas.ParkingLotResponse, status_code=status.HTTP_201_CREATED)
def create_lot(
    lot: schemas.ParkingLotCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(status_code=403, detail="Chỉ ADMIN hoặc MANAGER mới được đăng ký bãi")
    owner_id = current_user.id if current_user.role == "MANAGER" else None
    return crud.create_parking_lot(db=db, lot=lot, owner_id=owner_id)

@router.get("/lots/", response_model=List[schemas.ParkingLotResponse])
def read_lots(
    skip: int = 0,
    limit: int = 100,
    district: str | None = None,
    db: Session = Depends(get_db),
):
    return crud.get_parking_lots(db=db, skip=skip, limit=limit, district=district)

@router.get("/lots/manage", response_model=List[schemas.ParkingLotResponse])
def read_manageable_lots(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(crud.ParkingLot)
    if current_user.role == "MANAGER":
        query = query.filter(crud.ParkingLot.owner_id == current_user.id)
    elif current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem danh sách quản lý")
    return query.all()

@router.get("/lots/{lot_id}", response_model=schemas.ParkingLotResponse)
def read_lot(lot_id: int, db: Session = Depends(get_db)):
    db_lot = crud.get_parking_lot(db=db, lot_id=lot_id)
    if not db_lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    return db_lot

@router.put("/lots/{lot_id}", response_model=schemas.ParkingLotResponse)
def update_lot(lot_id: int, lot: schemas.ParkingLotCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(status_code=403, detail="Bạn không có quyền cập nhật bãi")
    owner_id = current_user.id if current_user.role == "MANAGER" else None
    try:
        updated_lot = crud.update_parking_lot(db=db, lot_id=lot_id, lot_data=lot, owner_id=owner_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not updated_lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe để cập nhật")
    return updated_lot

@router.put("/lots/{lot_id}/approve", response_model=schemas.ParkingLotResponse)
def approve_lot(lot_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    lot = crud.approve_parking_lot(db=db, lot_id=lot_id, approved=True)
    if not lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    record_audit(db, admin.id, "APPROVE_PARKING_LOT", "PARKING_LOT", lot_id)
    db.commit()
    return lot

@router.put("/lots/{lot_id}/reject", response_model=schemas.ParkingLotResponse)
def reject_lot(lot_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    lot = crud.approve_parking_lot(db=db, lot_id=lot_id, approved=False)
    if not lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    record_audit(db, admin.id, "REJECT_PARKING_LOT", "PARKING_LOT", lot_id)
    db.commit()
    return lot

@router.delete("/lots/{lot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lot(lot_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        deleted = crud.delete_parking_lot(db=db, lot_id=lot_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe để xóa")
    record_audit(db, admin.id, "DELETE_PARKING_LOT", "PARKING_LOT", lot_id)
    db.commit()
    return None
