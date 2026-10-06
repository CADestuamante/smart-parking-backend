from datetime import date

from pydantic import BaseModel


class DashboardResponse(BaseModel):
    from_date: date | None
    to_date: date | None
    parking_lot_count: int
    total_slots: int
    available_slots: int
    occupied_slots: int
    reservation_count: int
    holding_count: int
    checked_in_count: int
    completed_count: int
    expired_count: int
    online_count: int
    walk_in_count: int
    completed_revenue: float

class AdminDashboardResponse(DashboardResponse):
    pending_parking_lot_count: int
    approved_parking_lot_count: int
    rejected_parking_lot_count: int
    user_count: int
    manager_count: int

class DriverDashboardResponse(BaseModel):
    reputation_score: int
