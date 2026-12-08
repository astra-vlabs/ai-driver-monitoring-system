"""Vehicle management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Vehicle
from ..schemas import VehicleCreate, VehicleOut
from ..security import get_current_manager

router = APIRouter(prefix="/api/vehicles", tags=["vehicles"])


@router.get("/", response_model=List[VehicleOut])
def list_vehicles(db: Session = Depends(get_db), _m=Depends(get_current_manager)):
    return db.query(Vehicle).order_by(Vehicle.vehicle_id).all()


@router.post("/", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreate,
    db: Session = Depends(get_db),
    _m=Depends(get_current_manager),
):
    if db.query(Vehicle).filter(Vehicle.vehicle_id == payload.vehicle_id).first():
        raise HTTPException(status_code=409, detail="Vehicle already exists")
    vehicle = Vehicle(**payload.model_dump())
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle
