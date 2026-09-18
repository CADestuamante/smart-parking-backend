from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.modules.users.router import get_current_user
from app.modules.users.models import User
from app.modules.reservations import crud, schemas

router = APIRouter(prefix="/reservations", tags=["Reservations"])

@router.post("/", response_model=schemas.ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_reservation(
    reservation: schemas.ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if reservation.start_time.tzinfo is None or reservation.end_time.tzinfo is None:
        raise HTTPException(status_code=400, detail="Thời gian phải bao gồm múi giờ")
    if reservation.start_time >= reservation.end_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thời gian bắt đầu phải trước thời gian kết thúc"
        )

    try:
        return crud.create_reservation(db=db, reservation=reservation, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

@router.get("/me", response_model=List[schemas.ReservationResponse])
def get_my_reservations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return crud.get_user_reservations(db=db, user_id=current_user.id)

@router.get("/{reservation_id}", response_model=schemas.ReservationResponse)
def get_reservation_detail(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    res = crud.get_reservation_by_id(db=db, reservation_id=reservation_id)
    if not res or res.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy đơn đặt chỗ"
        )
    return res

@router.put("/{reservation_id}/check-in", response_model=schemas.ReservationResponse)
def check_in_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    res = crud.check_in(db=db, reservation_id=reservation_id, user_id=current_user.id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể Check-in (Đơn không tồn tại hoặc trạng thái không phải CONFIRMED)"
        )
    return res

@router.put("/{reservation_id}/check-out", response_model=schemas.ReservationResponse)
def check_out_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    res = crud.check_out(db=db, reservation_id=reservation_id, user_id=current_user.id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể Check-out (Đơn không tồn tại hoặc chưa Check-in)"
        )
    return res

@router.put("/{reservation_id}/cancel", response_model=schemas.ReservationResponse)
def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    res = crud.cancel_reservation(db=db, reservation_id=reservation_id, user_id=current_user.id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể hủy đơn đặt chỗ này"
        )
    return res