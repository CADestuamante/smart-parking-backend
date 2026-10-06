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

def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.User).offset(skip).limit(limit).all()

def get_user_by_id(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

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