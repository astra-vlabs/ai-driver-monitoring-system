"""Tests for the screenshot path builder and the SQLite incident store."""

from __future__ import annotations

from datetime import datetime

from storage.incident_store import IncidentStore
from storage.screenshots import build_screenshot_relpath


def test_screenshot_relpath_is_day_organised():
    dt = datetime(2026, 7, 1, 13, 4, 22, 500000)
    rel = build_screenshot_relpath("FATIGUE_ALERT", dt)
    assert rel == "2026-07-01/13-04-22-500_FATIGUE_ALERT.jpg"
    # Day folder first so the web view can group by it.
    assert rel.split("/")[0] == "2026-07-01"


def test_screenshot_relpath_sanitises_spaces():
    dt = datetime(2026, 7, 1, 1, 2, 3, 0)
    rel = build_screenshot_relpath("NO FACE", dt)
    assert rel == "2026-07-01/01-02-03-000_NO_FACE.jpg"


def _store() -> IncidentStore:
    return IncidentStore(":memory:")


def test_record_and_get_roundtrip():
    store = _store()
    iid = store.record(
        driver_id="DRV-1", vehicle_id="ZW-1", event_type="FATIGUE_ALERT",
        event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.75,
        gps={"lat": -17.8, "lng": 31.0}, screenshot_path="2026-07-01/x.jpg",
    )
    row = store.get(iid)
    assert row["event_type"] == "FATIGUE_ALERT"
    assert row["day"] == "2026-07-01"
    assert row["clock"] == "08:00:00"
    assert row["gps_lat"] == -17.8
    assert row["screenshot_path"] == "2026-07-01/x.jpg"
    store.close()


def test_list_filters_by_day_and_event():
    store = _store()
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.7)
    store.record(driver_id="D", vehicle_id="V", event_type="INTOXICATION_SUSPECTED",
                 event_time=datetime(2026, 7, 1, 9, 0, 0), confidence=0.9)
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 2, 10, 0, 0), confidence=0.6)

    assert len(store.list_incidents()) == 3
    assert len(store.list_incidents(day="2026-07-01")) == 2
    assert len(store.list_incidents(event_type="FATIGUE_ALERT")) == 2
    assert len(store.list_incidents(day="2026-07-01",
                                    event_type="INTOXICATION_SUSPECTED")) == 1
    store.close()


def test_list_is_newest_first():
    store = _store()
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.7)
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 20, 0, 0), confidence=0.7)
    rows = store.list_incidents()
    assert rows[0]["clock"] == "20:00:00"
    store.close()


def test_days_rollup_counts():
    store = _store()
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.7)
    store.record(driver_id="D", vehicle_id="V", event_type="INTOXICATION_SUSPECTED",
                 event_time=datetime(2026, 7, 1, 9, 0, 0), confidence=0.9)
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 2, 10, 0, 0), confidence=0.6)
    days = store.days()
    assert days[0]["day"] == "2026-07-02"          # newest first
    jul1 = next(d for d in days if d["day"] == "2026-07-01")
    assert jul1["total"] == 2
    assert jul1["fatigue"] == 1
    assert jul1["intoxication"] == 1
    store.close()


def test_summary_totals():
    store = _store()
    store.record(driver_id="D", vehicle_id="V", event_type="FATIGUE_ALERT",
                 event_time=datetime(2026, 7, 1, 8, 0, 0), confidence=0.7)
    store.record(driver_id="D", vehicle_id="V", event_type="INTOXICATION_SUSPECTED",
                 event_time=datetime(2026, 7, 1, 9, 0, 0), confidence=0.9)
    s = store.summary()
    assert s["total"] == 2
    assert s["fatigue"] == 1
    assert s["intoxication"] == 1
    assert s["by_type"]["FATIGUE_ALERT"] == 1
    store.close()
