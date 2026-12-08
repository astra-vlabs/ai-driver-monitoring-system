"""Integration tests for the FastAPI backend using an isolated SQLite DB."""

from __future__ import annotations

import importlib
import os

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Point the backend at a throwaway DB and known admin creds before import.
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret")
    monkeypatch.delenv("DEVICE_API_KEY", raising=False)

    # Reload modules so they pick up the patched environment.
    import backend.database as database
    import backend.security as security
    importlib.reload(database)
    importlib.reload(security)
    import backend.models  # noqa: F401
    importlib.reload(importlib.import_module("backend.models"))
    for mod in ("auth", "incidents", "drivers", "vehicles", "dashboard"):
        importlib.reload(importlib.import_module(f"backend.routers.{mod}"))
    import backend.main as main
    importlib.reload(main)

    with TestClient(main.app) as c:
        yield c


def _token(client) -> str:
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "secret"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _incident_payload(event_type="INTOXICATION_SUSPECTED"):
    return {
        "driver_id": "DRV-0042",
        "vehicle_id": "ZW-4521-H",
        "event_type": event_type,
        "timestamp": "2025-09-15T22:34:11Z",
        "confidence_score": 0.87,
        "gps_location": {"lat": -17.8292, "lng": 31.0522},
        "snapshot_url": None,
    }


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_device_can_post_incident(client):
    resp = client.post("/api/incidents/", json=_incident_payload())
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["event_type"] == "INTOXICATION_SUSPECTED"
    assert body["gps_lat"] == -17.8292


def test_incident_list_requires_auth(client):
    assert client.get("/api/incidents/").status_code == 401


def test_full_incident_flow_with_auth(client):
    client.post("/api/incidents/", json=_incident_payload("FATIGUE_ALERT"))
    token = _token(client)
    headers = {"Authorization": f"Bearer {token}"}

    listed = client.get("/api/incidents/", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    filtered = client.get(
        "/api/incidents/?event_type=INTOXICATION_SUSPECTED", headers=headers
    )
    assert filtered.json() == []


def test_dashboard_summary(client):
    client.post("/api/incidents/", json=_incident_payload("FATIGUE_ALERT"))
    client.post("/api/incidents/", json=_incident_payload("INTOXICATION_SUSPECTED"))
    token = _token(client)
    resp = client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_incidents"] == 2
    assert data["by_event_type"]["FATIGUE_ALERT"] == 1


def test_bad_login_rejected(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert resp.status_code == 401


def test_dashboard_home_renders(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Fleet Driver Monitoring" in resp.text
