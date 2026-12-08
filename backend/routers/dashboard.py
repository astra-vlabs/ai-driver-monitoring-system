"""Dashboard endpoints: JSON summary API + server-rendered HTML views."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Driver, Incident
from ..schemas import DashboardSummary, IncidentOut
from ..security import get_current_manager

router = APIRouter(tags=["dashboard"])

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "dashboard" / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


def _summary(db: Session) -> dict:
    total = db.query(func.count(Incident.id)).scalar() or 0
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    today = (
        db.query(func.count(Incident.id))
        .filter(Incident.event_time >= start_of_day)
        .scalar()
        or 0
    )
    by_type = dict(
        db.query(Incident.event_type, func.count(Incident.id))
        .group_by(Incident.event_type)
        .all()
    )
    active_drivers = db.query(func.count(Driver.id)).scalar() or 0
    recent = db.query(Incident).order_by(Incident.event_time.desc()).limit(10).all()
    return {
        "total_incidents": total,
        "incidents_today": today,
        "by_event_type": by_type,
        "active_drivers": active_drivers,
        "recent": recent,
    }


@router.get("/api/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), _m=Depends(get_current_manager)):
    """Summary statistics for the dashboard (manager auth required)."""
    data = _summary(db)
    data["recent"] = [IncidentOut.model_validate(i) for i in data["recent"]]
    return DashboardSummary(**data)


@router.get("/", response_class=HTMLResponse)
def dashboard_home(request: Request, db: Session = Depends(get_db)):
    """Server-rendered fleet dashboard (simple Jinja2 path).

    Read-only landing view; live/authenticated data is fetched via the JSON API.
    """
    data = _summary(db)
    return templates.TemplateResponse(
        request, "dashboard.html", {"summary": data}
    )
