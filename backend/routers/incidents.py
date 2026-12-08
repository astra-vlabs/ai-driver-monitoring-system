"""Incident endpoints: device ingestion + manager queries."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Driver, Incident, Vehicle
from ..schemas import IncidentCreate, IncidentOut
from ..security import get_current_manager, verify_device_api_key

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.post("/", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    x_api_key: Optional[str] = Header(default=None),
):
    """Receive a new incident report from an in-vehicle device.

    Authenticated with a device API key (not a manager JWT).
    """
    if not verify_device_api_key(x_api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid device API key")

    driver = db.query(Driver).filter(Driver.driver_id == payload.driver_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == payload.vehicle_id).first()

    incident = Incident(
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        event_type=payload.event_type,
        event_time=payload.timestamp,
        confidence_score=payload.confidence_score,
        gps_lat=payload.gps_location.lat if payload.gps_location else None,
        gps_lng=payload.gps_location.lng if payload.gps_location else None,
        snapshot_url=payload.snapshot_url,
        driver_fk=driver.id if driver else None,
        vehicle_fk=vehicle.id if vehicle else None,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


@router.get("/", response_model=List[IncidentOut])
def list_incidents(
    db: Session = Depends(get_db),
    _manager=Depends(get_current_manager),
    driver_id: Optional[str] = None,
    vehicle_id: Optional[str] = None,
    event_type: Optional[str] = None,
    limit: int = Query(default=100, le=1000),
    offset: int = 0,
):
    """List incidents with optional filters (manager auth required)."""
    query = db.query(Incident)
    if driver_id:
        query = query.filter(Incident.driver_id == driver_id)
    if vehicle_id:
        query = query.filter(Incident.vehicle_id == vehicle_id)
    if event_type:
        query = query.filter(Incident.event_type == event_type)
    return (
        query.order_by(Incident.event_time.desc()).offset(offset).limit(limit).all()
    )


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _manager=Depends(get_current_manager),
):
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident
