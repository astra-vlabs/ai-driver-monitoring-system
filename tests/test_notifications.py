"""Tests for notification payload building and channel routing."""

from __future__ import annotations

from alerts.notification import NotificationManager, build_incident_payload
from config_loader import Config


def test_build_payload_shape():
    payload = build_incident_payload(
        driver_id="DRV-0042",
        vehicle_id="ZW-4521-H",
        event_type="INTOXICATION_SUSPECTED",
        timestamp="2025-09-15T22:34:11Z",
        confidence_score=0.87345,
        gps_location={"lat": -17.8292, "lng": 31.0522},
        snapshot_url="https://server/incidents/snapshot_042.jpg",
    )
    assert payload["driver_id"] == "DRV-0042"
    assert payload["event_type"] == "INTOXICATION_SUSPECTED"
    assert payload["confidence_score"] == round(0.87345, 4)  # 4 dp
    assert payload["gps_location"] == {"lat": -17.8292, "lng": 31.0522}


def test_build_payload_allows_missing_gps():
    payload = build_incident_payload(
        driver_id="D",
        vehicle_id="V",
        event_type="FATIGUE_ALERT",
        timestamp="2025-01-01T00:00:00Z",
        confidence_score=0.5,
    )
    assert payload["gps_location"] is None
    assert payload["snapshot_url"] is None


def _manager(**notif) -> NotificationManager:
    cfg = Config({"notifications": notif})
    return NotificationManager(cfg)


def test_send_to_backend_noop_without_url():
    mgr = _manager(backend_url="")
    assert mgr.send_to_backend({"event_type": "X"}) is False


def test_sms_disabled_returns_false():
    mgr = _manager(backend_url="", sms_enabled=False)
    assert mgr.send_sms("hello") is False


def test_notify_incident_reports_backend_failure(monkeypatch):
    # No backend URL => backend send returns False, and the call must not raise.
    mgr = _manager(backend_url="", sms_enabled=False, email_enabled=False)
    payload = build_incident_payload(
        driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
        timestamp="2025-01-01T00:00:00Z", confidence_score=0.5,
    )
    results = mgr.notify_incident(payload)
    assert results["backend"] is False
    assert "sms" not in results  # disabled channels are skipped
