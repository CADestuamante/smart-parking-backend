from fastapi import APIRouter, Depends, HTTPException, Query, status
import logging
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.modules.users.router import get_current_user, require_manager
from app.modules.users.models import User
from app.modules.reservations import crud, schemas
from app.modules.payments import schemas as payment_schemas
from app.modules.audit.crud import record_audit
from app.core.email import send_booking_confirmation

router = APIRouter(prefix="/reservations", tags=["Reservations"])
logger = logging.getLogger(__name__)

@router.post("/", response_model=schemas.ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_reservation(
    reservation: schemas.ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if reservation.booking_type != "ONLINE":
        raise HTTPException(status_code=400, detail="Đơn online phải có booking_type là ONLINE")
    if current_user.reputation_score < 60:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Điểm uy tín dưới 60, không được đặt chỗ online",
        )
    try:
        created = crud.create_reservation(db=db, reservation=reservation, user_id=current_user.id)
        try:
            send_booking_confirmation(
                recipient=current_user.email,
                booking_code=created.booking_code,
                parking_name=created.parking_lot.name,
                parking_address=created.parking_lot.address,
                license_plate=created.license_plate,
            )
        except Exception:
            logger.exception("Không thể gửi email mã đặt chỗ cho reservation %s", created.id)
        return created
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

@router.post("/walk-in", response_model=schemas.ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_walk_in(
    reservation: schemas.WalkInCreate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    try:
        created = crud.create_walk_in(db=db, reservation=reservation, manager_id=manager.id)
        record_audit(db, manager.id, "CREATE_WALK_IN", "RESERVATION", created.id)
        db.commit()
        return created
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/gate-check-in", response_model=schemas.ReservationResponse)
def gate_check_in(
    check_in_data: schemas.GateCheckIn,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    reservation = crud.gate_check_in(
        db=db,
        booking_code=check_in_data.booking_code,
        guest_phone=check_in_data.guest_phone,
        license_plate=check_in_data.license_plate,
        manager_id=manager.id,
    )
    if not reservation:
        raise HTTPException(status_code=400, detail="Mã đặt chỗ hoặc thông tin xe không hợp lệ")
    record_audit(db, manager.id, "GATE_CHECK_IN", "RESERVATION", reservation.id)
    db.commit()
    return reservation

@router.get("/me", response_model=List[schemas.ReservationResponse])
def get_my_reservations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return crud.get_user_reservations(db=db, user_id=current_user.id)

@router.get("/manage", response_model=List[schemas.ReservationResponse])
def get_manager_reservations(
    parking_lot_id: int | None = None,
    reservation_status: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    allowed_statuses = {"HOLDING", "CHECKED_IN", "COMPLETED", "EXPIRED"}
    if reservation_status is not None and reservation_status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Trạng thái reservation không hợp lệ")
    return crud.get_manager_reservations(
        db=db,
        manager_id=manager.id,
        parking_lot_id=parking_lot_id,
        status=reservation_status,
    )

@router.patch("/{reservation_id}/manage", response_model=schemas.ReservationResponse)
def update_manager_reservation(
    reservation_id: int,
    reservation_data: schemas.ManagerReservationUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    reservation = crud.update_manager_reservation(
        db=db,
        reservation_id=reservation_id,
        manager_id=manager.id,
        reservation_data=reservation_data,
    )
    if not reservation:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn thuộc bãi của bạn")
    return reservation

@router.get("/{reservation_id}/payment", response_model=payment_schemas.PaymentResponse)
def get_reservation_payment(
    reservation_id: int,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    payment = crud.get_payment(db=db, reservation_id=reservation_id, manager_id=manager.id)
    if not payment:
        raise HTTPException(status_code=404, detail="Không tìm thấy thanh toán của đơn này")
    return payment

@router.get("/{reservation_id}/checkout-quote", response_model=schemas.CheckoutQuote)
def get_checkout_quote(
    reservation_id: int,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    amount = crud.get_checkout_quote(db, reservation_id=reservation_id, manager_id=manager.id)
    if amount is None:
        raise HTTPException(status_code=404, detail="Không thể báo giá đơn này")
    return {"amount": amount}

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
    current_user: User = Depends(require_manager)
):
    res = crud.manager_check_in(db=db, reservation_id=reservation_id, manager_id=current_user.id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể Check-in (Đơn không tồn tại hoặc trạng thái không phải HOLDING)"
        )
    record_audit(db, current_user.id, "MANAGER_CHECK_IN", "RESERVATION", reservation_id)
    db.commit()
    return res

@router.put("/{reservation_id}/check-out", response_model=schemas.ReservationResponse)
def check_out_reservation(
    reservation_id: int,
    payment: schemas.PaymentConfirmation,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    try:
        res = crud.check_out(
            db=db,
            reservation_id=reservation_id,
            manager_id=current_user.id,
            payment_method=payment.payment_method,
            amount=float(payment.amount),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể Check-out (Đơn không tồn tại hoặc chưa Check-in)"
        )
    record_audit(db, current_user.id, "CHECK_OUT_PAYMENT", "RESERVATION", reservation_id)
    db.commit()
    return res
