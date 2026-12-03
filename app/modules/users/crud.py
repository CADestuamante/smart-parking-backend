from sqlalchemy.orm import Session
from app.modules.users import models, schemas

def create_user(db: Session, user: schemas.UserCreate):
    db_user = models.User(
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        hashed_password=user.password,  # Lưu mật khẩu đã được mã hóa vào CSDL
        role=user.role.upper()
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_users(db: Session, skip: int = 0, limit: int = 100, role: str | None = None):
    query = db.query(models.User)
    if role is not None:
        query = query.filter(models.User.role == role)
    return query.offset(skip).limit(limit).all()

def get_user_by_id(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_reputation_history(db: Session, user_id: int, limit: int = 100):
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    entries = (
        db.query(models.ReputationHistory)
        .filter(models.ReputationHistory.user_id == user_id)
        .order_by(models.ReputationHistory.created_at.desc(), models.ReputationHistory.id.desc())
        .limit(limit)
        .all()
    )
    return {"reputation_score": user.reputation_score, "entries": entries}

def update_user(db: Session, user_id: int, user_data: schemas.UserCreate):
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    
    db_user.full_name = user_data.full_name
    db_user.phone = user_data.phone
    db_user.email = user_data.email
    db_user.hashed_password = user_data.password
    db_user.role = user_data.role.upper()
    
    db.commit()
    db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: int):
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return False
    db.delete(db_user)
    db.commit()
    return True

def update_driver(db: Session, user_id: int, user_data: schemas.DriverUpdate):
    db_driver = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "DRIVER",
    ).first()
    if not db_driver:
        return None
    db_driver.full_name = user_data.full_name
    db_driver.phone = user_data.phone
    db_driver.email = user_data.email
    db.commit()
    db.refresh(db_driver)
    return db_driver

def set_driver_active(db: Session, user_id: int, is_active: bool):
    db_driver = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "DRIVER",
    ).first()
    if not db_driver:
        return None
    db_driver.is_active = is_active
    db.commit()
    db.refresh(db_driver)
    return db_driver

def delete_driver(db: Session, user_id: int):
    from app.modules.audit.models import AuditLog
    from app.modules.reservations.models import Reservation

    db_driver = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "DRIVER",
    ).first()
    if not db_driver:
        return None
    has_reservations = db.query(Reservation.id).filter(Reservation.user_id == user_id).first()
    has_audit_logs = db.query(AuditLog.id).filter(AuditLog.actor_id == user_id).first()
    if has_reservations or has_audit_logs:
        raise ValueError("Tài xế có lịch sử hoạt động, không thể xóa để bảo toàn dữ liệu")
    db.delete(db_driver)
    db.commit()
    return True