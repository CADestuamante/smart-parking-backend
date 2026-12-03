from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.modules.users.models import User
from app.modules.users.router import get_current_user, require_admin, require_manager
from app.modules.parking import crud, schemas
from app.modules.parking.models import ParkingLotManagerRequest
from app.modules.audit.crud import record_audit

router = APIRouter(prefix="/parking", tags=["Parking"])

def resolve_open_lot_requests(db: Session, lot_id: int, request_type: str) -> None:
    db.query(ParkingLotManagerRequest).filter(
        ParkingLotManagerRequest.parking_lot_id == lot_id,
        ParkingLotManagerRequest.request_type == request_type,
        ParkingLotManagerRequest.status == "OPEN",
    ).update({ParkingLotManagerRequest.status: "RESOLVED"}, synchronize_session=False)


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


@router.post(
    "/lots/{lot_id}/requests",
    response_model=schemas.ParkingLotManagerRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lot_manager_request(
    lot_id: int,
    request: schemas.ParkingLotManagerRequestCreate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    lot = crud.get_parking_lot(db, lot_id)
    if not lot or lot.owner_id != manager.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi thuộc quyền quản lý của bạn")
    if request.request_type == "BAN_APPEAL" and not lot.is_banned:
        raise HTTPException(status_code=409, detail="Bãi này hiện không bị cấm")
    if request.request_type == "REVIEW_REMINDER" and lot.status != "PENDING":
        raise HTTPException(status_code=409, detail="Bãi này hiện không chờ duyệt")
    existing = db.query(ParkingLotManagerRequest).filter(
        ParkingLotManagerRequest.parking_lot_id == lot_id,
        ParkingLotManagerRequest.request_type == request.request_type,
        ParkingLotManagerRequest.status == "OPEN",
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Yêu cầu này đang chờ ADMIN xử lý")
    manager_request = ParkingLotManagerRequest(
        parking_lot_id=lot_id,
        manager_id=manager.id,
        request_type=request.request_type,
        message=request.message,
    )
    db.add(manager_request)
    db.commit()
    db.refresh(manager_request)
    return {
        "id": manager_request.id,
        "parking_lot_id": lot.id,
        "parking_lot_name": lot.name,
        "manager_name": manager.full_name,
        "request_type": manager_request.request_type,
        "message": manager_request.message,
        "status": manager_request.status,
        "created_at": manager_request.created_at,
    }


@router.get("/lots/requests", response_model=List[schemas.ParkingLotManagerRequestResponse])
def read_lot_manager_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ParkingLotManagerRequest, crud.ParkingLot, User).join(
        crud.ParkingLot, ParkingLotManagerRequest.parking_lot_id == crud.ParkingLot.id,
    ).join(User, ParkingLotManagerRequest.manager_id == User.id)
    if current_user.role == "MANAGER":
        query = query.filter(ParkingLotManagerRequest.manager_id == current_user.id)
    elif current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem yêu cầu")
    rows = query.order_by(
        ParkingLotManagerRequest.created_at.desc(),
    ).all()
    return [
        {
            "id": request.id,
            "parking_lot_id": lot.id,
            "parking_lot_name": lot.name,
            "manager_name": manager.full_name,
            "request_type": request.request_type,
            "message": request.message,
            "status": request.status,
            "created_at": request.created_at,
        }
        for request, lot, manager in rows
    ]


@router.put("/lots/requests/{request_id}/resolve", response_model=schemas.ParkingLotManagerRequestResponse)
def resolve_lot_manager_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    manager_request = db.query(ParkingLotManagerRequest).filter(
        ParkingLotManagerRequest.id == request_id,
    ).first()
    if not manager_request:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu")
    manager_request.status = "RESOLVED"
    db.commit()
    return next(
        request for request in read_lot_manager_requests(db, admin)
        if request["id"] == request_id
    )

@router.get("/lots/{lot_id}", response_model=schemas.ParkingLotResponse)
def read_lot(lot_id: int, db: Session = Depends(get_db)):
    db_lot = crud.get_parking_lot(db=db, lot_id=lot_id)
    if not db_lot or db_lot.is_banned:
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
    resolve_open_lot_requests(db, lot_id, "REVIEW_REMINDER")
    record_audit(db, admin.id, "APPROVE_PARKING_LOT", "PARKING_LOT", lot_id)
    db.commit()
    return lot

@router.put("/lots/{lot_id}/reject", response_model=schemas.ParkingLotResponse)
def reject_lot(lot_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    lot = crud.approve_parking_lot(db=db, lot_id=lot_id, approved=False)
    if not lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    resolve_open_lot_requests(db, lot_id, "REVIEW_REMINDER")
    record_audit(db, admin.id, "REJECT_PARKING_LOT", "PARKING_LOT", lot_id)
    db.commit()
    return lot

@router.put("/lots/{lot_id}/ban", response_model=schemas.ParkingLotResponse)
def set_lot_ban_status(
    lot_id: int,
    update: schemas.ParkingLotBanUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    lot = crud.set_parking_lot_banned(db, lot_id=lot_id, is_banned=update.is_banned)
    if not lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi đỗ xe")
    if not update.is_banned:
        resolve_open_lot_requests(db, lot_id, "BAN_APPEAL")
    action = "BAN_PARKING_LOT" if update.is_banned else "UNBAN_PARKING_LOT"
    record_audit(db, admin.id, action, "PARKING_LOT", lot_id)
    db.commit()
    return lot

@router.put("/lots/{lot_id}/operational", response_model=schemas.ParkingLotResponse)
def set_lot_operational_status(
    lot_id: int,
    update: schemas.ParkingLotOperationalUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(status_code=403, detail="Bạn không có quyền thay đổi trạng thái kinh doanh của bãi")
    owner_id = current_user.id if current_user.role == "MANAGER" else None
    lot = crud.set_parking_lot_operational(
        db,
        lot_id=lot_id,
        is_operational=update.is_operational,
        owner_id=owner_id,
    )
    if not lot:
        raise HTTPException(status_code=404, detail="Không tìm thấy bãi thuộc quyền quản lý của bạn")
    action = "RESUME_PARKING_LOT" if update.is_operational else "SUSPEND_PARKING_LOT"
    record_audit(db, current_user.id, action, "PARKING_LOT", lot_id)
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
