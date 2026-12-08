"""End-to-end monitoring pipeline (hardware-independent orchestration).

``main.py`` owns the camera loop; this module owns the per-frame decision logic
so it can be tested by feeding synthetic landmark frames instead of a camera.

On a fatigue or intoxication detection it saves a timestamp-stamped screenshot
and records the incident to the local SQLite store (which the embedded Flask web
view reads). "No face detected" is surfaced for display but never sounds an
alarm.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import numpy as np

from alerts.alarm import AlertManager
from alerts.notification import NotificationManager, build_incident_payload
from detection.feature_extractor import FeatureExtractor
from gps.gps_reader import GPSReader
from inference.ml_model import load_classifier
from inference.state import Classification, DriverState
from storage.incident_store import IncidentStore
from storage.screenshots import save_screenshot

logger = logging.getLogger(__name__)

# States that constitute a loggable incident (screenshot + DB record).
_INCIDENT_STATES = (DriverState.FATIGUE_ALERT, DriverState.INTOXICATION_SUSPECTED)


def iso_utc(epoch_seconds: float) -> str:
    """ISO-8601 UTC timestamp (``...Z``) for an epoch time."""
    return (
        datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


class MonitoringPipeline:
    """Owns feature extraction, classification, alerting, logging and notification.

    The camera and face detector are injected as the caller drives the loop and
    passes in landmarks (and optionally the raw frame for screenshots), keeping
    this class free of cv2/dlib imports.
    """

    def __init__(self, config, serial_link=None):
        self.config = config
        self.serial_link = serial_link  # SerialAlertLink or None (owned by caller)
        self.thresholds = config.get_path("thresholds", {})
        self.driver_id = config.get_path("identity.driver_id", "DRV-0000")
        self.vehicle_id = config.get_path("identity.vehicle_id", "UNREG-0000")
        self.intox_persist = float(self.thresholds.get("intox_persist_seconds", 8.0))
        self.absent_seconds = float(
            config.get_path("camera.absent_alert_seconds", 5.0)
        )

        self.snapshot_dir = config.get_path("runtime.snapshot_dir", "incidents")
        self.save_snapshots = bool(
            config.get_path("runtime.save_incident_snapshots", True)
        )
        self.incident_cooldown = float(
            config.get_path("runtime.incident_cooldown_seconds", 20)
        )

        self.extractor = FeatureExtractor(
            self.thresholds,
            compute_pose=not config.get_path("runtime.headless", False),
            calibrate=bool(config.get_path("detection.calibrate", True)),
        )
        # A non-normal state must persist this long before it triggers alarms,
        # screenshots or the hardware call — kills single-frame false positives.
        self.state_confirm = float(config.get_path("runtime.state_confirm_seconds", 1.2))
        self.classifier = load_classifier(config)
        self.alerts = AlertManager(
            alarm_sound_path=config.get_path("alerts.alarm_sound_path", "assets/alarm.mp3"),
            voice_enabled=config.get_path("alerts.voice_enabled", True),
            voice_rate=config.get_path("alerts.voice_rate", 150),
            min_seconds_between_alerts=config.get_path(
                "alerts.min_seconds_between_alerts", 5.0
            ),
        )
        self.notifier = NotificationManager(config)
        self.gps = GPSReader(config)
        self.gps.open()

        self.store = IncidentStore(config.get_path("runtime.incident_db", "incidents.db"))

        self._intox_since: Optional[float] = None
        self._last_face_ts: Optional[float] = None
        self._notified_intox = False
        self._last_incident_ts: dict = {}  # event_type -> monotonic-ish timestamp
        self._candidate_state: Optional[DriverState] = None
        self._candidate_since: Optional[float] = None
        self.last_features = None
        self.last_classification: Optional[Classification] = None

    # --- per-frame entry points ---------------------------------------------
    def process_landmarks(
        self,
        landmarks: np.ndarray,
        timestamp: float,
        frame_size=(640, 480),
        frame: Optional[np.ndarray] = None,
    ) -> Classification:
        """Run one frame with a face present.

        ``frame`` is the raw BGR image; when supplied it is used to capture an
        annotated screenshot on a fatigue/intoxication incident.
        """
        self._last_face_ts = timestamp
        features = self.extractor.update(landmarks, timestamp, frame_size)
        result = self.classifier.classify(features)
        self.last_features = features          # exposed for --diagnose
        self.last_classification = result
        self._handle(result, timestamp, frame)
        return result

    def process_no_face(self, timestamp: float) -> Optional[Classification]:
        """Handle a frame where no face was detected.

        Surfaces DRIVER_ABSENT for the display/web view once the face has been
        missing beyond the grace period, but deliberately does NOT sound an
        alarm for this condition.
        """
        if self._last_face_ts is None:
            self._last_face_ts = timestamp
            return None
        if (timestamp - self._last_face_ts) >= self.absent_seconds:
            return Classification(DriverState.DRIVER_ABSENT, confidence=1.0)
        return None

    def _confirmed(self, state: DriverState, timestamp: float) -> bool:
        """True once ``state`` has held continuously for ``state_confirm`` seconds.

        Debounces the classifier so a single jittery frame can't fire an alarm,
        a screenshot or the hardware call.
        """
        if state != self._candidate_state:
            self._candidate_state = state
            self._candidate_since = timestamp
        held = timestamp - (self._candidate_since
                            if self._candidate_since is not None else timestamp)
        return held >= self.state_confirm

    # --- routing -------------------------------------------------------------
    def _handle(
        self, result: Classification, timestamp: float, frame: Optional[np.ndarray]
    ) -> None:
        state = result.state
        confirmed = self._confirmed(state, timestamp)

        if state == DriverState.NORMAL or not confirmed:
            # Nothing acted upon until a non-normal state has persisted.
            if state == DriverState.NORMAL:
                self._intox_since = None
                self._notified_intox = False
            return

        # Local alert for the confirmed non-normal state.
        self.alerts.trigger(state, timestamp)

        # Fatigue / intoxication: signal the microcontroller and log the incident.
        if state in _INCIDENT_STATES:
            self._send_hardware_alert(timestamp)
            self._maybe_log_incident(result, timestamp, frame)

        # Intoxication must persist further before we escalate to the employer.
        if state == DriverState.INTOXICATION_SUSPECTED:
            if self._intox_since is None:
                self._intox_since = timestamp
            elif (
                not self._notified_intox
                and (timestamp - self._intox_since) >= self.intox_persist
            ):
                self._notify(result, timestamp)
                self._notified_intox = True
        else:
            self._intox_since = None
            self._notified_intox = False

    def _send_hardware_alert(self, timestamp: float) -> None:
        """Write the ALERT command to the SIM800L board (rate-limited by the link)."""
        if self.serial_link is None:
            return
        try:
            self.serial_link.send_alert(timestamp)
        except Exception as exc:  # hardware must never break the monitoring loop
            logger.warning("Hardware ALERT send failed: %s", exc)

    def _maybe_log_incident(
        self, result: Classification, timestamp: float, frame: Optional[np.ndarray]
    ) -> Optional[int]:
        """Capture a screenshot and record the incident, honouring the cooldown."""
        event = result.state.value
        last = self._last_incident_ts.get(event)
        if last is not None and (timestamp - last) < self.incident_cooldown:
            return None
        self._last_incident_ts[event] = timestamp

        event_dt = datetime.fromtimestamp(timestamp)  # local wall-clock
        screenshot_path = None
        if frame is not None and self.save_snapshots:
            try:
                screenshot_path = save_screenshot(
                    frame, event, event_dt, self.snapshot_dir,
                    driver_id=self.driver_id, vehicle_id=self.vehicle_id,
                )
            except Exception as exc:  # screenshots must never break the loop
                logger.warning("Screenshot capture failed: %s", exc)

        incident_id = self.store.record(
            driver_id=self.driver_id,
            vehicle_id=self.vehicle_id,
            event_type=event,
            event_time=event_dt,
            confidence=result.confidence,
            gps=self.gps.poll(),
            screenshot_path=screenshot_path,
        )
        logger.info("Logged incident #%s [%s] screenshot=%s",
                    incident_id, event, screenshot_path)
        return incident_id

    def _notify(self, result: Classification, timestamp: float) -> None:
        payload = build_incident_payload(
            driver_id=self.driver_id,
            vehicle_id=self.vehicle_id,
            event_type=result.state.value,
            timestamp=iso_utc(timestamp),
            confidence_score=result.confidence,
            gps_location=self.gps.poll(),
            snapshot_url=None,
        )
        logger.warning("Escalating incident: %s", payload["event_type"])
        self.notifier.notify_incident(payload)

    def shutdown(self) -> None:
        self.alerts.stop()
        self.gps.close()
        self.store.close()
