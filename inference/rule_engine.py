"""Rule-based threshold classifier (Option A — MVP baseline).

Interpretable, requires no training data, and runs comfortably on embedded
hardware. Consumes a :class:`~detection.feature_extractor.Features` snapshot and
returns a :class:`~inference.state.Classification`.

Both classifiers (this and :mod:`inference.ml_model`) expose the same
``classify(features) -> Classification`` interface so they are interchangeable.
"""

from __future__ import annotations

from detection.feature_extractor import Features

from .state import Classification, DriverState


class RuleEngine:
    """Threshold-driven state classifier.

    All decision boundaries come from the ``thresholds`` config block; nothing is
    hardcoded here beyond how the signals are combined.
    """

    def __init__(self, thresholds: dict):
        t = thresholds
        self.ear_threshold = float(t.get("ear_threshold", 0.25))
        self.perclos_threshold = float(t.get("perclos_threshold", 0.15))
        self.mar_threshold = float(t.get("mar_threshold", 0.60))
        self.yawn_fatigue_count = int(t.get("yawn_fatigue_count", 3))
        self.blink_low_rate = float(t.get("blink_low_rate_per_min", 8))
        self.head_pitch_threshold = float(t.get("head_pitch_threshold", 25))
        self.intox_erratic_threshold = float(t.get("intox_erratic_threshold", 15.0))

    def classify(self, features: Features) -> Classification:
        f = features
        reasons: dict = {}

        # --- Intoxication: erratic head movement is the strongest single signal ---
        if f.head_movement >= self.intox_erratic_threshold:
            reasons["head_movement"] = f.head_movement
            confidence = min(1.0, f.head_movement / (2.0 * self.intox_erratic_threshold))
            return Classification(
                DriverState.INTOXICATION_SUSPECTED,
                confidence=max(0.6, confidence),
                reasons=reasons,
            )

        # --- Fatigue: confirmed by PERCLOS, head drop, or repeated yawns ---
        fatigue_hits = 0
        if f.perclos >= self.perclos_threshold:
            reasons["perclos"] = f.perclos
            fatigue_hits += 1
        if abs(f.head_pitch) >= self.head_pitch_threshold:
            reasons["head_pitch"] = f.head_pitch
            fatigue_hits += 1
        if f.yawn_count >= self.yawn_fatigue_count:
            reasons["yawn_count"] = float(f.yawn_count)
            fatigue_hits += 1

        if fatigue_hits >= 1:
            confidence = min(1.0, 0.5 + 0.25 * fatigue_hits)
            return Classification(
                DriverState.FATIGUE_ALERT, confidence=confidence, reasons=reasons
            )

        # --- Early warning: milder signs of drowsiness ---
        # Trust the extractor's calibrated ``eyes_closed`` flag — re-checking the
        # raw EAR against a fixed threshold here would undo the per-driver
        # calibration and flag every low-EAR (but awake) face.
        warning_hits = 0
        if f.eyes_closed:
            reasons["ear"] = f.ear
            warning_hits += 1
        if 0 < f.yawn_count < self.yawn_fatigue_count:
            reasons["yawn_count"] = float(f.yawn_count)
            warning_hits += 1
        if f.blink_rate and f.blink_rate < self.blink_low_rate:
            reasons["blink_rate"] = f.blink_rate
            warning_hits += 1

        if warning_hits >= 1:
            return Classification(
                DriverState.DROWSY_WARNING, confidence=0.5, reasons=reasons
            )

        return Classification(DriverState.NORMAL, confidence=0.9)
