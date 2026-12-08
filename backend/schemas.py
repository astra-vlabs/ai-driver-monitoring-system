"""Pydantic request/response schemas for the backend API."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class GPSLocation(BaseModel):
    lat: float
    lng: float


class IncidentCreate(BaseModel):
    """Incoming incident report from an in-vehicle device.

    Matches the device payload in system.md §4.6.
    """

    driver_id: str
    vehicle_id: str
    event_type: str
    timestamp: datetime
    confidence_score: float = Field(ge=0.0, le=1.0)
    gps_location: Optional[GPSLocation] = None
    snapshot_url: Optional[str] = None


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    driver_id: str
    vehicle_id: str
    event_type: str
    event_time: datetime
    confidence_score: float
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    snapshot_url: Optional[str] = None
    received_at: datetime


class DriverCreate(BaseModel):
    driver_id: str
    name: str = ""
    phone: str = ""


class DriverOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    driver_id: str
    name: str
    phone: str


class VehicleCreate(BaseModel):
    vehicle_id: str
    make_model: str = ""


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: str
    make_model: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DashboardSummary(BaseModel):
    total_incidents: int
    incidents_today: int
    by_event_type: dict
    active_drivers: int
    recent: List[IncidentOut]
