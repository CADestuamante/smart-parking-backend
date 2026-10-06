from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.parking.models import ParkingLot
from app.modules.payments.models import Payment
from app.modules.reservations.models import Reservation
from app.modules.reports.schemas import AdminDashboardResponse, DashboardResponse, DriverDashboardResponse
from app.modules.users.models import User
from app.modules.users.router import get_current_user, require_admin, require_manager

router = APIRouter(prefix="/reports", tags=["Reports"])


def _build_dashboard(
    db: Session,
    from_date: date | None,
    to_date: date | None,
    manager_id: int | None = None,
) -> DashboardResponse:
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=400, detail="from_date phải trước hoặc bằng to_date")

    lot_query = db.query(ParkingLot).filter(ParkingLot.status == "APPROVED")
    if manager_id is not None:
        lot_query = lot_query.filter(ParkingLot.owner_id == manager_id)
    lots = lot_query.all()
    lot_ids = [lot.id for lot in lots]

    reservation_query = db.query(Reservation).filter(Reservation.parking_lot_id.in_(lot_ids))
    if from_date:
        reservation_query = reservation_query.filter(
            Reservation.created_at >= datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        )
    if to_date:
        reservation_query = reservation_query.filter(
            Reservation.created_at < datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        )
    reservations = reservation_query.all() if lot_ids else []

    reservation_ids = [reservation.id for reservation in reservations]
    revenue = 0.0
    if reservation_ids:
        revenue = float(
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.reservation_id.in_(reservation_ids), Payment.status == "PAID")
            .scalar()
            or 0
        )

    counts = {status: 0 for status in ["HOLDING", "CHECKED_IN", "COMPLETED", "EXPIRED"]}
    booking_types = {"ONLINE": 0, "WALK_IN": 0}
    for reservation in reservations:
        counts[reservation.status] = counts.get(reservation.status, 0) + 1
        booking_types[reservation.booking_type] = booking_types.get(reservation.booking_type, 0) + 1

    total_slots = sum(lot.total_slots for lot in lots)
    available_slots = sum(lot.available_slots for lot in lots)
    return DashboardResponse(
        from_date=from_date,
        to_date=to_date,
        parking_lot_count=len(lots),
        total_slots=total_slots,
        available_slots=available_slots,
        occupied_slots=max(0, total_slots - available_slots),
        reservation_count=len(reservations),
        holding_count=counts["HOLDING"],
        checked_in_count=counts["CHECKED_IN"],
        completed_count=counts["COMPLETED"],
        expired_count=counts["EXPIRED"],
        online_count=booking_types["ONLINE"],
        walk_in_count=booking_types["WALK_IN"],
        completed_revenue=revenue,
    )

@router.get("/driver-dashboard", response_model=DriverDashboardResponse)
def get_driver_dashboard(
    db: Session = Depends(get_db),
    driver: User = Depends(get_current_user),
):
    if driver.role != "DRIVER":
        raise HTTPException(status_code=403, detail="Dashboard này chỉ dành cho DRIVER")
    return DriverDashboardResponse(reputation_score=driver.reputation_score)


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "ADMIN":
        return _build_dashboard(db, from_date, to_date)
    if current_user.role == "MANAGER":
        return _build_dashboard(db, from_date, to_date, manager_id=current_user.id)
    raise HTTPException(status_code=403, detail="Chỉ ADMIN hoặc MANAGER mới được xem báo cáo")

@router.get("/manager-dashboard", response_model=DashboardResponse)
def get_manager_dashboard(
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    return _build_dashboard(db, from_date, to_date, manager_id=manager.id)

@router.get("/admin-dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    dashboard = _build_dashboard(db, from_date, to_date)
    return AdminDashboardResponse(
        **dashboard.model_dump(),
        pending_parking_lot_count=db.query(ParkingLot).filter(ParkingLot.status == "PENDING").count(),
        approved_parking_lot_count=db.query(ParkingLot).filter(ParkingLot.status == "APPROVED").count(),
        rejected_parking_lot_count=db.query(ParkingLot).filter(ParkingLot.status == "REJECTED").count(),
        user_count=db.query(User).count(),
        manager_count=db.query(User).filter(User.role == "MANAGER").count(),
    )
