"""Tests for the orchestration pipeline (no camera / cv2 required)."""

from __future__ import annotations

from config_loader import Config
from inference.state import DriverState
from pipeline import MonitoringPipeline, iso_utc
from tests.conftest import make_landmarks


def _config(thresholds) -> Config:
    return Config(
        {
            "thresholds": thresholds,
            "identity": {"driver_id": "DRV-0042", "vehicle_id": "ZW-4521-H"},
            "camera": {"absent_alert_seconds": 5.0},
            # Deterministic tests: raw thresholds (no per-driver calibration) and
            # no debounce delay. Calibration/debounce get their own tests below.
            "detection": {"calibrate": False},
            "runtime": {
                "headless": True,
                "incident_db": ":memory:",     # per-instance in-memory store
                "save_incident_snapshots": False,
                "incident_cooldown_seconds": 0.0,
                "state_confirm_seconds": 0.0,
            },
            "alerts": {
                "alarm_sound_path": "assets/alarm.mp3",
                "voice_enabled": False,
                "min_seconds_between_alerts": 0.0,
            },
            "notifications": {"backend_url": "", "sms_enabled": False,
                              "email_enabled": False},
            "gps": {"enabled": False},
        }
    )


def test_iso_utc_format():
    assert iso_utc(0).endswith("Z")
    assert iso_utc(0) == "1970-01-01T00:00:00Z"


def test_pipeline_classifies_open_face_as_normal(thresholds):
    pipe = MonitoringPipeline(_config(thresholds))
    result = pipe.process_landmarks(make_landmarks(eye_open=True), timestamp=0.0)
    assert result.state == DriverState.NORMAL
    pipe.shutdown()


def test_pipeline_flags_closed_eyes_over_time(thresholds):
    pipe = MonitoringPipeline(_config(thresholds))
    closed = make_landmarks(eye_open=False)
    result = None
    for i in range(40):
        result = pipe.process_landmarks(closed, timestamp=float(i))
    # Sustained closure pushes PERCLOS past threshold => fatigue.
    assert result.state == DriverState.FATIGUE_ALERT
    pipe.shutdown()


def test_pipeline_driver_absent_after_grace(thresholds):
    pipe = MonitoringPipeline(_config(thresholds))
    assert pipe.process_no_face(0.0) is None       # first miss starts the timer
    assert pipe.process_no_face(2.0) is None        # still within grace
    late = pipe.process_no_face(10.0)               # past 5s grace
    assert late is not None and late.state == DriverState.DRIVER_ABSENT
    pipe.shutdown()


class _RecorderLink:
    """Captures serial ALERTs the pipeline would send to the microcontroller."""

    def __init__(self):
        self.calls = []

    def send_alert(self, timestamp=None):
        self.calls.append(timestamp)
        return True


def test_fatigue_sends_hardware_alert(thresholds):
    link = _RecorderLink()
    pipe = MonitoringPipeline(_config(thresholds), serial_link=link)
    closed = make_landmarks(eye_open=False)
    for i in range(40):
        pipe.process_landmarks(closed, timestamp=float(i))
    assert link.calls, "expected an ALERT sent to the microcontroller on fatigue"
    pipe.shutdown()


def test_intoxication_sends_hardware_alert(thresholds, monkeypatch):
    link = _RecorderLink()
    pipe = MonitoringPipeline(_config(thresholds), serial_link=link)
    from inference.state import Classification
    monkeypatch.setattr(
        pipe.classifier, "classify",
        lambda f: Classification(DriverState.INTOXICATION_SUSPECTED, confidence=0.9),
    )
    pipe.process_landmarks(make_landmarks(eye_open=True), timestamp=0.0)
    assert link.calls == [0.0]
    pipe.shutdown()


def test_normal_state_sends_no_hardware_alert(thresholds):
    link = _RecorderLink()
    pipe = MonitoringPipeline(_config(thresholds), serial_link=link)
    pipe.process_landmarks(make_landmarks(eye_open=True), timestamp=0.0)
    assert link.calls == []
    pipe.shutdown()


def test_fatigue_writes_alert_bytes_end_to_end(thresholds):
    """Full chain: detection -> pipeline -> SerialAlertLink -> exact wire bytes."""
    from hardware.serial_link import SerialAlertLink

    class _FakeSerial:
        def __init__(self):
            self.written = []
            self.is_open = True

        def write(self, data):
            self.written.append(data)
            return len(data)

        def flush(self):
            pass

        def close(self):
            self.is_open = False

    fake = _FakeSerial()
    link = SerialAlertLink("COM_TEST", transport=fake)
    pipe = MonitoringPipeline(_config(thresholds), serial_link=link)
    closed = make_landmarks(eye_open=False)
    for i in range(40):
        pipe.process_landmarks(closed, timestamp=float(i))
    # Exactly what SIM800L_Emergency_Alert_System.ino waits for.
    assert b"ALERT\n" in fake.written
    pipe.shutdown()


def _low_ear_open_face():
    """An awake driver whose open-eye EAR is naturally low (~0.22) — the exact
    case that made the old fixed-0.25 threshold cry 'fatigue' on every face."""
    face = make_landmarks(eye_open=True)
    for eye in (slice(36, 42), slice(42, 48)):
        pts = face[eye]
        cy = pts[:, 1].mean()
        face[eye][:, 1] = cy + (pts[:, 1] - cy) * 0.55
    return face


def _realtime_config(thresholds):
    cfg = _config(thresholds)
    cfg["detection"] = {"calibrate": True}          # calibration ON (real behaviour)
    cfg["runtime"]["state_confirm_seconds"] = 1.2
    cfg["thresholds"] = dict(thresholds, calibration_seconds=4.0,
                             perclos_min_window_seconds=12)
    return cfg


def test_awake_low_ear_driver_never_false_positives(thresholds):
    """The reported bug: an awake face must NOT be flagged fatigue/intox."""
    link = _RecorderLink()
    pipe = MonitoringPipeline(_realtime_config(thresholds), serial_link=link)
    face = _low_ear_open_face()
    last = None
    for i in range(600):                    # 30s at 20fps, eyes open the whole time
        last = pipe.process_landmarks(face, timestamp=i * 0.05)
    assert pipe.extractor.calibrated
    assert last.state == DriverState.NORMAL
    assert link.calls == []                 # no hardware ALERT / phone call
    assert pipe.store.list_incidents() == []  # nothing logged
    pipe.shutdown()


def test_genuinely_drowsy_driver_is_flagged(thresholds):
    """After calibrating on open eyes, sustained closure must still trigger."""
    link = _RecorderLink()
    pipe = MonitoringPipeline(_realtime_config(thresholds), serial_link=link)
    open_face = _low_ear_open_face()
    closed = make_landmarks(eye_open=False)
    t = 0.0
    for _ in range(120):                    # 6s awake -> calibrate
        pipe.process_landmarks(open_face, timestamp=t); t += 0.05
    for _ in range(500):                    # 25s eyes closed -> drowsy
        pipe.process_landmarks(closed, timestamp=t); t += 0.05
    fatigue = [x for x in pipe.store.list_incidents()
               if x["event_type"] == "FATIGUE_ALERT"]
    assert fatigue, "a real drowsy episode must still be caught"
    pipe.shutdown()


def test_debounce_suppresses_single_frame_false_positive(thresholds):
    from inference.state import Classification
    cfg = _config(thresholds)
    cfg["runtime"]["state_confirm_seconds"] = 1.5   # must persist 1.5s
    link = _RecorderLink()
    pipe = MonitoringPipeline(cfg, serial_link=link)

    # One lone intox frame then back to normal -> nothing should fire.
    import inference.state as st
    seq = iter([DriverState.INTOXICATION_SUSPECTED, DriverState.NORMAL,
                DriverState.NORMAL])
    def classify(_f):
        return Classification(next(seq), confidence=0.9)
    pipe.classifier.classify = classify
    face = make_landmarks(eye_open=True)
    pipe.process_landmarks(face, timestamp=0.0)   # intox (1 frame)
    pipe.process_landmarks(face, timestamp=0.1)   # normal
    pipe.process_landmarks(face, timestamp=0.2)   # normal
    assert link.calls == []                        # debounced away
    assert pipe.store.list_incidents() == []
    pipe.shutdown()


def test_debounce_allows_sustained_state(thresholds):
    from inference.state import Classification
    cfg = _config(thresholds)
    cfg["runtime"]["state_confirm_seconds"] = 1.5
    link = _RecorderLink()
    pipe = MonitoringPipeline(cfg, serial_link=link)
    pipe.classifier.classify = lambda _f: Classification(
        DriverState.FATIGUE_ALERT, confidence=0.9)
    face = make_landmarks(eye_open=True)
    pipe.process_landmarks(face, timestamp=0.0)    # t=0: not yet confirmed
    assert link.calls == []
    pipe.process_landmarks(face, timestamp=2.0)    # persisted 2s > 1.5 -> fires
    assert link.calls == [2.0]
    pipe.shutdown()


def test_pipeline_without_link_does_not_crash(thresholds):
    pipe = MonitoringPipeline(_config(thresholds), serial_link=None)
    closed = make_landmarks(eye_open=False)
    for i in range(40):
        pipe.process_landmarks(closed, timestamp=float(i))  # must not raise
    pipe.shutdown()


def test_no_face_does_not_sound_alarm(thresholds, monkeypatch):
    pipe = MonitoringPipeline(_config(thresholds))
    fired = []
    monkeypatch.setattr(pipe.alerts, "trigger",
                        lambda state, ts: fired.append(state))
    pipe.process_no_face(0.0)
    pipe.process_no_face(10.0)  # DRIVER_ABSENT surfaced, but no alarm
    assert fired == []
    pipe.shutdown()


def test_fatigue_logs_incident_to_store(thresholds):
    pipe = MonitoringPipeline(_config(thresholds))
    closed = make_landmarks(eye_open=False)
    for i in range(40):
        pipe.process_landmarks(closed, timestamp=float(i))
    incidents = pipe.store.list_incidents()
    assert incidents, "expected at least one logged fatigue incident"
    assert incidents[0]["event_type"] == "FATIGUE_ALERT"
    assert incidents[0]["screenshot_path"] is None  # no frame passed in this test
    pipe.shutdown()


def test_incident_cooldown_limits_duplicate_logging(thresholds):
    cfg = _config(thresholds)
    cfg["runtime"]["incident_cooldown_seconds"] = 100.0
    pipe = MonitoringPipeline(cfg)
    closed = make_landmarks(eye_open=False)
    for i in range(60):
        pipe.process_landmarks(closed, timestamp=float(i))
    # A single episode within the cooldown window logs exactly once.
    fatigue = [x for x in pipe.store.list_incidents()
               if x["event_type"] == "FATIGUE_ALERT"]
    assert len(fatigue) == 1
    pipe.shutdown()


def test_pipeline_intoxication_notifies_after_persist(thresholds, monkeypatch):
    pipe = MonitoringPipeline(_config(thresholds))

    sent = {}
    monkeypatch.setattr(
        pipe.notifier, "notify_incident", lambda payload: sent.update(payload) or {}
    )

    intox = make_landmarks(eye_open=True)
    # Force the classifier to report intoxication regardless of features.
    from inference.state import Classification

    monkeypatch.setattr(
        pipe.classifier,
        "classify",
        lambda f: Classification(DriverState.INTOXICATION_SUSPECTED, confidence=0.9),
    )

    pipe.process_landmarks(intox, timestamp=0.0)
    assert sent == {}  # not yet persisted long enough
    pipe.process_landmarks(intox, timestamp=10.0)  # > intox_persist_seconds (8)
    assert sent.get("event_type") == "INTOXICATION_SUSPECTED"
    assert sent.get("driver_id") == "DRV-0042"
    pipe.shutdown()
