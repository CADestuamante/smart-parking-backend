from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.modules.reservations import crud, schemas
from app.modules.users.crud import get_user_by_id
from app.modules.parking.crud import get_parking_slot

router = APIRouter(prefix="/reservations", tags=["Reservations"])

@router.post("/", response_model=schemas.ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_reservation(reservation: schemas.ReservationCreate, db: Session = Depends(get_db)):
    if not get_user_by_id(db, user_id=reservation.user_id):
        raise HTTPException(status_code=404, detail="Người dùng (user_id) không tồn tại")
    if not get_parking_slot(db, slot_id=reservation.slot_id):
        raise HTTPException(status_code=404, detail="Vị trí đỗ xe (slot_id) không tồn tại")
    
    return crud.create_reservation(db=db, reservation=reservation)

@router.get("/", response_model=List[schemas.ReservationResponse])
def read_reservations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_reservations(db=db, skip=skip, limit=limit)

@router.get("/{reservation_id}", response_model=schemas.ReservationResponse)
def read_reservation(reservation_id: int, db: Session = Depends(get_db)):
    db_res = crud.get_reservation(db=db, reservation_id=reservation_id)
    if not db_res:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn đặt chỗ")
    return db_res

@router.put("/{reservation_id}", response_model=schemas.ReservationResponse)
def update_reservation(reservation_id: int, reservation: schemas.ReservationCreate, db: Session = Depends(get_db)):
    updated = crud.update_reservation(db=db, reservation_id=reservation_id, reservation_data=reservation)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn đặt chỗ để cập nhật")
    return updated

@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reservation(reservation_id: int, db: Session = Depends(get_db)):
    deleted = crud.delete_reservation(db=db, reservation_id=reservation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn đặt chỗ để xóa")
    return None