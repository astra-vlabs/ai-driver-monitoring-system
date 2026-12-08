"""Driver management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Driver
from ..schemas import DriverCreate, DriverOut
from ..security import get_current_manager

router = APIRouter(prefix="/api/drivers", tags=["drivers"])


@router.get("/", response_model=List[DriverOut])
def list_drivers(db: Session = Depends(get_db), _m=Depends(get_current_manager)):
    return db.query(Driver).order_by(Driver.driver_id).all()


@router.post("/", response_model=DriverOut, status_code=status.HTTP_201_CREATED)
def create_driver(
    payload: DriverCreate,
    db: Session = Depends(get_db),
    _m=Depends(get_current_manager),
):
    if db.query(Driver).filter(Driver.driver_id == payload.driver_id).first():
        raise HTTPException(status_code=409, detail="Driver already exists")
    driver = Driver(**payload.model_dump())
    db.add(driver)
    db.commit()
    db.refresh(driver)
    return driver


@router.get("/{driver_id}", response_model=DriverOut)
def get_driver(
    driver_id: str, db: Session = Depends(get_db), _m=Depends(get_current_manager)
):
    driver = db.query(Driver).filter(Driver.driver_id == driver_id).first()
    if driver is None:
        raise HTTPException(status_code=404, detail="Driver not found")
    return driver
