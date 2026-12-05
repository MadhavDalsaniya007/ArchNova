from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.auth import create_token, hash_password, resolve_owner, verify_password
from app.db import get_db
from app.models import CreditsLog, Plan, User
from app.schemas import AuthResponse, LoginRequest, RegisterRequest, UserOut

router = APIRouter(tags=["Auth & Credits"])


@router.post("/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")
    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        credits=20,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Sync guest plans to newly registered user
    if payload.guest_id:
        db.query(Plan).filter(Plan.guest_id == payload.guest_id, Plan.user_id.is_(None)).update(
            {"user_id": user.id}
        )
        db.commit()

    return AuthResponse(access_token=create_token(user.id), user=UserOut.model_validate(user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if payload.guest_id:
        db.query(Plan).filter(Plan.guest_id == payload.guest_id, Plan.user_id.is_(None)).update(
            {"user_id": user.id}
        )
        db.commit()
    return AuthResponse(access_token=create_token(user.id), user=UserOut.model_validate(user))


@router.get("/credits")
def get_credits(owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    owner_key, user, guest = owner_info
    credits = user.credits if user else (guest.credits if guest else 20)
    logs = (
        db.query(CreditsLog)
        .filter(CreditsLog.owner == owner_key)
        .order_by(CreditsLog.created_at.desc())
        .limit(15)
        .all()
    )
    return {
        "owner": owner_key,
        "credits": credits,
        "is_guest": user is None,
        "user": UserOut.model_validate(user) if user else None,
        "logs": [{"delta": l.delta, "reason": l.reason, "created_at": l.created_at} for l in logs],
    }
