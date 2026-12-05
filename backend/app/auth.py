from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from app.config import settings
from app.db import get_db
from app.models import Activity, CreditsLog, Guest, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": datetime.utcnow() + timedelta(days=7)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_current_user_optional(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id = int(payload.get("sub", 0))
    except (JWTError, ValueError):
        return None
    return db.query(User).filter(User.id == user_id).first()


def resolve_owner(
    user: Optional[User] = Depends(get_current_user_optional),
    x_guest_id: Optional[str] = Header(default=None, alias="X-Guest-Id"),
    db: Session = Depends(get_db),
) -> tuple[str, Optional[User], Optional[Guest]]:
    if user is not None:
        return f"user:{user.id}", user, None
    gid = (x_guest_id or "guest-default").strip()[:64]
    guest = db.query(Guest).filter(Guest.id == gid).first()
    if guest is None:
        guest = Guest(id=gid, credits=20)
        db.add(guest)
        db.commit()
        db.refresh(guest)
    return f"guest:{guest.id}", None, guest


def deduct_credits(
    db: Session,
    owner_key: str,
    user: Optional[User],
    guest: Optional[Guest],
    amount: int,
    reason: str,
) -> int:
    if amount <= 0:
        return user.credits if user else (guest.credits if guest else 20)
    holder = user or guest
    if holder is None:
        return 20
    if holder.credits < amount:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient credits (need {amount}, have {holder.credits}).",
        )
    holder.credits -= amount
    db.add(CreditsLog(owner=owner_key, delta=-amount, reason=reason))
    db.commit()
    db.refresh(holder)
    return holder.credits


def refund_credits(
    db: Session,
    owner_key: str,
    user: Optional[User],
    guest: Optional[Guest],
    amount: int,
    reason: str,
) -> int:
    holder = user or guest
    if holder is None or amount <= 0:
        return 0
    holder.credits += amount
    db.add(CreditsLog(owner=owner_key, delta=amount, reason=f"Refund: {reason}"))
    db.commit()
    db.refresh(holder)
    return holder.credits


def log_activity(db: Session, owner_key: str, action: str) -> None:
    db.add(Activity(owner=owner_key, action=action[:160]))
    db.commit()
