from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.exc import UnknownHashError

from app.core.database import get_db
from app.core.security import (
    verify_password,
    create_access_token,
    hash_password,
    SECRET_KEY,
    ALGORITHM,
)
from app.modules.users import crud, schemas, models

router = APIRouter(prefix="/users", tags=["Users"])

LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW = timedelta(minutes=15)
login_attempts: dict[str, list[datetime]] = {}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/users/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token không hợp lệ hoặc đã hết hạn",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    user = db.query(models.User).filter(models.User.email == email).first()
    if user is None or not user.is_active:
        raise credentials_exception
    return user

def require_admin(current_user: models.User = Depends(get_current_user)):
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bạn không có quyền thực hiện thao tác này")
    return current_user

def require_manager(current_user: models.User = Depends(get_current_user)):
    if current_user.role != "MANAGER":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ chủ bãi mới được thực hiện thao tác này")
    return current_user

@router.post("/", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email này đã được đăng ký")
    
    user.role = "DRIVER"
    user.password = hash_password(user.password)
    return crud.create_user(db=db, user=user)

@router.post("/manager-register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register_manager(user: schemas.UserCreate, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email này đã được đăng ký")
    user.role = "MANAGER"
    user.password = hash_password(user.password)
    return crud.create_user(db=db, user=user)

@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    recent_attempts = [
        attempt for attempt in login_attempts.get(form_data.username, [])
        if now - attempt < LOGIN_WINDOW
    ]
    if len(recent_attempts) >= LOGIN_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Quá nhiều lần đăng nhập sai, vui lòng thử lại sau 15 phút")
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if user is not None and not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")
    password_valid = False
    if user:
        try:
            password_valid = verify_password(form_data.password, user.hashed_password)
        except (UnknownHashError, ValueError):
            password_valid = False
    if not password_valid:
        recent_attempts.append(now)
        login_attempts[form_data.username] = recent_attempts
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_attempts.pop(form_data.username, None)
    
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/manage", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def create_managed_user(
    user: schemas.AdminUserCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    if db.query(models.User).filter(models.User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email này đã được đăng ký")
    user_data = schemas.UserCreate(**user.model_dump())
    user_data.password = hash_password(user_data.password)
    created_user = crud.create_user(db=db, user=user_data)
    from app.modules.audit.crud import record_audit
    record_audit(db, actor_id=_.id, action="CREATE_USER", resource_type="USER", resource_id=created_user.id)
    db.commit()
    return created_user

@router.get("/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user

@router.get("/me/reputation-history", response_model=schemas.DriverReputationHistoryResponse)
def get_my_reputation_history(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "DRIVER":
        raise HTTPException(status_code=403, detail="Lịch sử điểm chỉ dành cho tài xế")
    return crud.get_reputation_history(db, current_user.id)

@router.get("/", response_model=List[schemas.UserResponse])
def read_users(
    skip: int = 0,
    limit: int = 100,
    role: str | None = Query(None),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    if role is not None and role not in {"ADMIN", "MANAGER", "DRIVER"}:
        raise HTTPException(status_code=400, detail="Vai trò không hợp lệ")
    return crud.get_users(db=db, skip=skip, limit=limit, role=role)

@router.patch("/drivers/{user_id}", response_model=schemas.UserResponse)
def update_driver(
    user_id: int,
    user_data: schemas.DriverUpdate,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    duplicate_email = db.query(models.User).filter(
        models.User.email == user_data.email,
        models.User.id != user_id,
    ).first()
    duplicate_phone = db.query(models.User).filter(
        models.User.phone == user_data.phone,
        models.User.phone.isnot(None),
        models.User.id != user_id,
    ).first()
    if duplicate_email or duplicate_phone:
        raise HTTPException(status_code=409, detail="Email hoặc số điện thoại đã được sử dụng")
    driver = crud.update_driver(db, user_id=user_id, user_data=user_data)
    if not driver:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài xế")
    from app.modules.audit.crud import record_audit
    record_audit(db, admin.id, "UPDATE_DRIVER", "USER", driver.id)
    db.commit()
    return driver

@router.delete("/drivers/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_driver(
    user_id: int,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    try:
        deleted = crud.delete_driver(db, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài xế")
    from app.modules.audit.crud import record_audit
    record_audit(db, admin.id, "DELETE_DRIVER", "USER", user_id)
    db.commit()
    return None

@router.patch("/drivers/{user_id}/status", response_model=schemas.UserResponse)
def set_driver_status(
    user_id: int,
    status_update: schemas.DriverStatusUpdate,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    driver = crud.set_driver_active(db, user_id=user_id, is_active=status_update.is_active)
    if not driver:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài xế")
    from app.modules.audit.crud import record_audit
    action = "UNLOCK_DRIVER" if driver.is_active else "LOCK_DRIVER"
    record_audit(db, admin.id, action, "USER", driver.id)
    db.commit()
    return driver

@router.get("/{user_id}", response_model=schemas.UserResponse)
def read_user(user_id: int, db: Session = Depends(get_db), _: models.User = Depends(require_admin)):
    db_user = crud.get_user_by_id(db, user_id=user_id)
    if not db_user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    return db_user

@router.put("/{user_id}", response_model=schemas.UserResponse)
def update_user(user_id: int, user: schemas.UserCreate, db: Session = Depends(get_db), _: models.User = Depends(require_admin)):
    user.password = hash_password(user.password)
    updated_user = crud.update_user(db=db, user_id=user_id, user_data=user)
    if not updated_user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng để cập nhật")
    return updated_user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db), _: models.User = Depends(require_admin)):
    deleted = crud.delete_user(db=db, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng để xóa")
    return None