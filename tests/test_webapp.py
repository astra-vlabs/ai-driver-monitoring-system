"""Tests for the embedded Flask web view."""

from __future__ import annotations

import os
from datetime import datetime

import pytest

pytest.importorskip("flask")

from storage.incident_store import IncidentStore  # noqa: E402
from webapp import create_app  # noqa: E402


@pytest.fixture()
def app_ctx(tmp_path):
    store = IncidentStore(":memory:")
    shots = tmp_path / "incidents"
    # A real screenshot file so the image route can serve it.
    rel = "2026-07-01/08-00-00-000_FATIGUE_ALERT.jpg"
    img_path = shots / rel
    img_path.parent.mkdir(parents=True, exist_ok=True)
    img_path.write_bytes(b"\xff\xd8\xff\xe0JPEGDATA")  # fake but non-empty

    store.record(driver_id="DRV-1", vehicle_id="ZW-1", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.75,
                 gps={"lat": -17.8, "lng": 31.0}, screenshot_path=rel)
    store.record(driver_id="DRV-1", vehicle_id="ZW-1",
                 event_type="INTOXICATION_SUSPECTED",
                 event_time=datetime(2026, 7, 1, 9, 30, 0), confidence=0.9)

    app = create_app(store, str(shots))
    app.config.update(TESTING=True)
    yield app.test_client(), store
    store.close()


def test_healthz(app_ctx):
    client, _ = app_ctx
    assert client.get("/healthz").json == {"status": "ok"}


def test_cors_header_present(app_ctx):
    # Required for the Flutter web (Chrome) build to read responses.
    client, _ = app_ctx
    for path in ("/healthz", "/api/summary", "/api/incidents"):
        resp = client.get(path)
        assert resp.headers.get("Access-Control-Allow-Origin") == "*", path


def test_index_lists_days_and_stats(app_ctx):
    client, _ = app_ctx
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Incident overview" in html
    assert "2026-07-01" in html      # day card present
    assert "Fatigue" in html         # human label from event_label filter


def test_day_view_shows_incidents(app_ctx):
    client, _ = app_ctx
    resp = client.get("/day/2026-07-01")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "08:00:00" in html
    assert "09:30:00" in html


def test_unknown_day_is_404(app_ctx):
    client, _ = app_ctx
    assert client.get("/day/1999-01-01").status_code == 404


def test_incident_detail(app_ctx):
    client, _ = app_ctx
    resp = client.get("/incident/1")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Incident #1" in html
    assert "-17.80000, 31.00000" in html  # GPS formatted


def test_missing_incident_is_404(app_ctx):
    client, _ = app_ctx
    assert client.get("/incident/999").status_code == 404


def test_screenshot_is_served(app_ctx):
    client, _ = app_ctx
    resp = client.get("/screenshots/2026-07-01/08-00-00-000_FATIGUE_ALERT.jpg")
    assert resp.status_code == 200
    assert resp.get_data() == b"\xff\xd8\xff\xe0JPEGDATA"


def test_api_incidents_json(app_ctx):
    client, _ = app_ctx
    data = client.get("/api/incidents").json
    assert len(data) == 2
    data_intox = client.get("/api/incidents?event_type=INTOXICATION_SUSPECTED").json
    assert len(data_intox) == 1


def test_api_incidents_enriched_for_mobile(app_ctx):
    client, _ = app_ctx
    fatigue = next(i for i in client.get("/api/incidents").json
                   if i["event_type"] == "FATIGUE_ALERT")
    # Mirrors the web labels/tones + gives a relative screenshot URL.
    assert fatigue["event_label"] == "Fatigue"
    assert fatigue["event_tone"] == "warn"
    assert fatigue["screenshot_url"] == \
        "/screenshots/2026-07-01/08-00-00-000_FATIGUE_ALERT.jpg"
    intox = next(i for i in client.get("/api/incidents").json
                 if i["event_type"] == "INTOXICATION_SUSPECTED")
    assert intox["screenshot_url"] is None  # no screenshot recorded


def test_api_single_incident(app_ctx):
    client, _ = app_ctx
    resp = client.get("/api/incident/1")
    assert resp.status_code == 200
    assert resp.json["id"] == 1
    assert resp.json["event_label"] == "Fatigue"
    assert client.get("/api/incident/999").status_code == 404


def test_api_summary(app_ctx):
    client, _ = app_ctx
    s = client.get("/api/summary").json
    assert s["total"] == 2
    assert s["fatigue"] == 1
    assert s["intoxication"] == 1


def test_api_days(app_ctx):
    client, _ = app_ctx
    days = client.get("/api/days").json
    assert days[0]["day"] == "2026-07-01"
    assert days[0]["total"] == 2


def test_api_status_without_provider(app_ctx):
    client, _ = app_ctx
    assert client.get("/api/status").json == {}


def test_api_status_with_provider(tmp_path):
    store = IncidentStore(":memory:")
    status = {"serial": {"connected": True, "port": "COM3", "baud": 115200},
              "camera": {"connected": True, "source": "Local camera (device index 0)"}}
    app = create_app(store, str(tmp_path), status_provider=lambda: status)
    app.config.update(TESTING=True)
    resp = app.test_client().get("/api/status")
    assert resp.status_code == 200
    assert resp.json["serial"]["port"] == "COM3"
    assert resp.json["camera"]["connected"] is True
    store.close()
