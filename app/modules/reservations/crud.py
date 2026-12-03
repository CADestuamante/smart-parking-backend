from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import secrets
from app.modules.reservations import models, schemas
from app.modules.parking.models import ParkingLot
from app.modules.payments.models import Payment
from app.modules.users.models import ReputationHistory

HOLDING_MINUTES = 15
NO_SHOW_REPUTATION_PENALTY = 20
CHECKOUT_REPUTATION_REWARD = 10

def expire_holding_reservations(db: Session) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=HOLDING_MINUTES)
    reservations = db.query(models.Reservation).filter(
        models.Reservation.status == "HOLDING",
        models.Reservation.created_at <= cutoff,
    ).with_for_update().all()
    for reservation in reservations:
        reservation.status = "EXPIRED"
        reservation.parking_lot.available_slots += 1
        if reservation.user is not None:
            previous_score = reservation.user.reputation_score
            reservation.user.reputation_score = max(
                0,
                previous_score - NO_SHOW_REPUTATION_PENALTY,
            )
            points_delta = reservation.user.reputation_score - previous_score
            if points_delta:
                db.add(ReputationHistory(
                    user_id=reservation.user_id,
                    reservation_id=reservation.id,
                    points_delta=points_delta,
                    reason="Không check-in trong thời gian giữ chỗ",
                ))
    return len(reservations)

def generate_booking_code(db: Session) -> str:
    for _ in range(100):
        code = f"{secrets.randbelow(10000):04d}"
        if not db.query(models.Reservation).filter(models.Reservation.booking_code == code).first():
            return code
    raise ValueError("Không thể tạo mã đặt chỗ, vui lòng thử lại")

def check_lot_availability(db: Session, parking_lot_id: int) -> bool:
    lot = db.query(ParkingLot).filter(ParkingLot.id == parking_lot_id).first()
    if not lot or lot.status != "APPROVED" or lot.is_banned or not lot.is_operational or lot.available_slots < 1:
        return False
    active_reservations = db.query(models.Reservation).filter(
        models.Reservation.parking_lot_id == parking_lot_id,
        models.Reservation.status.in_(["HOLDING", "CHECKED_IN"]),
    ).count()
    return active_reservations < lot.total_slots

def create_reservation(db: Session, reservation: schemas.ReservationCreate, user_id: int):
    expire_holding_reservations(db)
    lot = (
        db.query(ParkingLot)
        .filter(ParkingLot.id == reservation.parking_lot_id)
        .with_for_update()
        .first()
    )
    if not lot or lot.status != "APPROVED":
        raise ValueError("Không tìm thấy bãi đỗ xe đã được duyệt")
    if lot.is_banned:
        raise ValueError("Bãi đỗ xe đã bị ADMIN cấm")
    if not lot.is_operational:
        raise ValueError("Bãi đỗ xe đang tạm ngưng kinh doanh")
    if not check_lot_availability(db, reservation.parking_lot_id):
        raise ValueError("Bãi đỗ xe đã hết chỗ")

    rate = lot.hourly_rate
    booking_time = datetime.now(timezone.utc)

    db_reservation = models.Reservation(
        user_id=user_id,
        parking_lot_id=reservation.parking_lot_id,
        start_time=booking_time,
        end_time=booking_time,
        total_price=round(float(rate), 2),
        status="HOLDING",
        booking_code=generate_booking_code(db),
        license_plate=reservation.license_plate,
        guest_phone=reservation.guest_phone,
        booking_type=reservation.booking_type,
        payment_method=reservation.payment_method,
    )
    lot.available_slots -= 1
    db.add(db_reservation)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(db_reservation)
    return db_reservation

def create_walk_in(db: Session, reservation: schemas.WalkInCreate, manager_id: int):
    lot = db.query(ParkingLot).filter(
        ParkingLot.id == reservation.parking_lot_id,
        ParkingLot.owner_id == manager_id,
        ParkingLot.status == "APPROVED",
        ParkingLot.is_banned.is_(False),
        ParkingLot.is_operational.is_(True),
    ).with_for_update().first()
    if not lot or lot.available_slots < 1:
        raise ValueError("Bãi đỗ của bạn đã hết chỗ, bị cấm hoặc đang tạm ngưng")
    now = datetime.now(timezone.utc)
    rate = float(lot.hourly_rate)
    db_reservation = models.Reservation(
        parking_lot_id=lot.id,
        start_time=now,
        end_time=now + timedelta(hours=1),
        total_price=rate,
        status="CHECKED_IN",
        booking_code=generate_booking_code(db),
        license_plate=reservation.license_plate,
        guest_phone=reservation.guest_phone,
        booking_type="WALK_IN",
    )
    lot.available_slots -= 1
    db.add(db_reservation)
    db.commit()
    db.refresh(db_reservation)
    return db_reservation

def get_user_reservations(db: Session, user_id: int):
    expire_holding_reservations(db)
    db.commit()
    return (
        db.query(models.Reservation)
        .filter(models.Reservation.user_id == user_id)
        .order_by(models.Reservation.created_at.desc())
        .all()
    )

def get_reservation_by_id(db: Session, reservation_id: int):
    expire_holding_reservations(db)
    db.commit()
    return db.query(models.Reservation).filter(models.Reservation.id == reservation_id).first()

def get_manager_reservations(
    db: Session,
    manager_id: int,
    parking_lot_id: int | None = None,
    status: str | None = None,
):
    expire_holding_reservations(db)
    db.commit()
    query = db.query(models.Reservation).join(ParkingLot).filter(ParkingLot.owner_id == manager_id)
    if parking_lot_id is not None:
        query = query.filter(models.Reservation.parking_lot_id == parking_lot_id)
    if status is not None:
        query = query.filter(models.Reservation.status == status)
    return query.order_by(models.Reservation.created_at.desc()).all()

def update_manager_reservation(
    db: Session,
    reservation_id: int,
    manager_id: int,
    reservation_data: schemas.ManagerReservationUpdate,
):
    db_res = db.query(models.Reservation).join(ParkingLot).filter(
        models.Reservation.id == reservation_id,
        ParkingLot.owner_id == manager_id,
        models.Reservation.status.in_(["HOLDING", "CHECKED_IN"]),
    ).first()
    if not db_res:
        return None
    for key, value in reservation_data.model_dump(exclude_unset=True).items():
        setattr(db_res, key, value)
    db.commit()
    db.refresh(db_res)
    return db_res

def check_in(db: Session, reservation_id: int, user_id: int):
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.user_id == user_id
    ).first()
    if not db_res or db_res.status != "HOLDING":
        return None
    db_res.status = "CHECKED_IN"
    db.commit()
    db.refresh(db_res)
    return db_res

def gate_check_in(
    db: Session,
    booking_code: str,
    guest_phone: str,
    license_plate: str,
    manager_id: int,
):
    expire_holding_reservations(db)
    db_res = db.query(models.Reservation).join(ParkingLot).filter(
        models.Reservation.booking_code == booking_code,
        models.Reservation.guest_phone == guest_phone,
        models.Reservation.license_plate == license_plate,
        models.Reservation.status == "HOLDING",
        ParkingLot.owner_id == manager_id,
    ).first()
    if not db_res:
        return None
    db_res.status = "CHECKED_IN"
    db.commit()
    db.refresh(db_res)
    return db_res

def calculate_checkout_amount(reservation: models.Reservation, checkout_time: datetime) -> float:
    start_time = reservation.start_time
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)

    hourly_rate = float(reservation.total_price)
    planned_seconds = (reservation.end_time - reservation.start_time).total_seconds()
    if planned_seconds > 0:
        planned_hours = max(1.0, round(planned_seconds / 3600, 2))
        hourly_rate /= planned_hours

    duration_hours = max(1.0, round((checkout_time - start_time).total_seconds() / 3600, 2))
    return round(duration_hours * hourly_rate, 2)


def get_checkout_quote(db: Session, reservation_id: int, manager_id: int) -> float | None:
    reservation = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.status == "CHECKED_IN",
    ).first()
    if not reservation or reservation.parking_lot.owner_id != manager_id or reservation.payment is not None:
        return None
    return calculate_checkout_amount(reservation, datetime.now(timezone.utc))


def check_out(
    db: Session,
    reservation_id: int,
    manager_id: int,
    payment_method: str,
    amount: float,
):
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.status == "CHECKED_IN",
    ).first()
    if not db_res or db_res.parking_lot.owner_id != manager_id:
        return None
    if db_res.payment is not None:
        raise ValueError("Đơn này đã có thanh toán")
    checkout_time = datetime.now(timezone.utc)
    calculated_amount = calculate_checkout_amount(db_res, checkout_time)
    if round(amount, 2) != calculated_amount:
        raise ValueError("Số tiền đã thay đổi, hãy tải lại báo giá trước khi xác nhận")

    db_res.status = "COMPLETED"
    db_res.end_time = checkout_time
    db_res.total_price = calculated_amount
    db_res.payment_method = payment_method
    db_res.parking_lot.available_slots += 1
    if db_res.user is not None:
        previous_score = db_res.user.reputation_score
        db_res.user.reputation_score = min(
            100,
            previous_score + CHECKOUT_REPUTATION_REWARD,
        )
        points_delta = db_res.user.reputation_score - previous_score
        if points_delta:
            db.add(ReputationHistory(
                user_id=db_res.user_id,
                reservation_id=db_res.id,
                points_delta=points_delta,
                reason="Hoàn tất gửi xe và checkout",
            ))
    db.add(Payment(
        reservation_id=db_res.id,
        amount=db_res.total_price,
        payment_method=payment_method,
        status="PAID",
    ))
    db.commit()
    db.refresh(db_res)
    return db_res

def get_payment(db: Session, reservation_id: int, manager_id: int):
    return db.query(Payment).join(models.Reservation).join(ParkingLot).filter(
        Payment.reservation_id == reservation_id,
        ParkingLot.owner_id == manager_id,
    ).first()

def manager_check_in(db: Session, reservation_id: int, manager_id: int):
    expire_holding_reservations(db)
    db_res = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id,
        models.Reservation.status == "HOLDING",
    ).first()
    if not db_res or db_res.parking_lot.owner_id != manager_id:
        return None
    db_res.status = "CHECKED_IN"
    db.commit()
    db.refresh(db_res)
    return db_res