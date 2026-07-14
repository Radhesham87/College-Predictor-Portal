from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import (create_access_token, get_current_user, hash_password,
                    verify_password)
from ..config import settings
from ..db import User, get_db
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        full_name=payload.full_name,
        email=payload.email,
        mobile=payload.mobile,
        state=payload.state,
        city=payload.city,
        hashed_password=hash_password(payload.password),
        role="user",
        is_active=True,
        is_approved=not settings.REQUIRE_ADMIN_APPROVAL,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    if not user.is_approved and user.role != "admin":
        raise HTTPException(status_code=403, detail="Account pending admin approval")
    token = create_access_token(user.email, user.role)
    return TokenOut(access_token=token, role=user.role,
                    full_name=user.full_name, is_approved=user.is_approved)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
