"""Fleet-manager authentication endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Manager
from ..schemas import LoginRequest, TokenResponse
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.username == payload.username).first()
    if manager is None or not verify_password(payload.password, manager.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(subject=manager.username)
    return TokenResponse(access_token=token)


def ensure_default_manager(db: Session, username: str, password: str) -> None:
    """Create a manager account if it does not already exist (bootstrap helper)."""
    if db.query(Manager).filter(Manager.username == username).first():
        return
    db.add(Manager(username=username, password_hash=hash_password(password)))
    db.commit()
