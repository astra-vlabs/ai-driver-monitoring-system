"""Tests for the geometric feature functions and rolling-window extractor."""

from __future__ import annotations

import numpy as np

from detection.feature_extractor import (
    FeatureExtractor,
    average_ear,
    eye_aspect_ratio,
    mouth_aspect_ratio,
)
from tests.conftest import make_landmarks


def test_open_eye_has_higher_ear_than_closed():
    open_ear = average_ear(make_landmarks(eye_open=True))
    closed_ear = average_ear(make_landmarks(eye_open=False))
    assert open_ear > 0.25 > closed_ear


def test_ear_formula_matches_manual_computation():
    eye = make_landmarks(eye_open=True)[36:42]
    expected = (
        np.linalg.norm(eye[1] - eye[5]) + np.linalg.norm(eye[2] - eye[4])
    ) / (2 * np.linalg.norm(eye[0] - eye[3]))
    assert np.isclose(eye_aspect_ratio(eye), expected)


def test_eye_aspect_ratio_rejects_wrong_shape():
    try:
        eye_aspect_ratio(np.zeros((5, 2)))
    except ValueError:
        return
    raise AssertionError("expected ValueError for non-6-point eye")


def test_yawn_raises_mar_above_threshold():
    assert mouth_aspect_ratio(make_landmarks(mouth_open=True)) > 0.6
    assert mouth_aspect_ratio(make_landmarks(mouth_open=False)) < 0.6


def test_perclos_rises_when_eyes_stay_closed(thresholds):
    ext = FeatureExtractor(thresholds, compute_pose=False, calibrate=False)
    closed = make_landmarks(eye_open=False)
    feats = None
    for i in range(30):
        feats = ext.update(closed, timestamp=float(i))
    assert feats.perclos > 0.9
    assert feats.eyes_closed is True


def test_perclos_low_when_eyes_open(thresholds):
    ext = FeatureExtractor(thresholds, compute_pose=False, calibrate=False)
    open_face = make_landmarks(eye_open=True)
    feats = None
    for i in range(30):
        feats = ext.update(open_face, timestamp=float(i))
    assert feats.perclos == 0.0


def test_blink_is_counted_on_close_then_open(thresholds):
    ext = FeatureExtractor(thresholds, compute_pose=False, calibrate=False)
    open_face = make_landmarks(eye_open=True)
    closed = make_landmarks(eye_open=False)
    t = 0.0
    for _ in range(3):
        ext.update(open_face, timestamp=t); t += 0.1
        ext.update(closed, timestamp=t); t += 0.1
        feats = ext.update(open_face, timestamp=t); t += 0.1
    # Three close->open transitions => three blinks in the last minute.
    assert feats.blink_rate == 3


def test_sustained_open_mouth_counts_one_yawn(thresholds):
    ext = FeatureExtractor(thresholds, compute_pose=False, calibrate=False)
    yawn = make_landmarks(mouth_open=True)
    feats = None
    for i in range(10):  # >= yawn_consec_frames (3) sustained
        feats = ext.update(yawn, timestamp=float(i))
    assert feats.yawn_count == 1


def test_calibration_adapts_to_a_low_ear_driver(thresholds):
    # A driver whose open-eye EAR is ~0.22 would look "asleep" at the fixed 0.25.
    # After calibration the effective threshold drops below their open-eye value,
    # so open eyes are NOT flagged closed.
    from detection.feature_extractor import Features  # noqa: F401
    import numpy as np
    from tests.conftest import make_landmarks

    # Build a face whose open-eye EAR is deliberately low (~0.22).
    low = make_landmarks(eye_open=True)
    # Squeeze the eyelids a little to lower EAR.
    for eye in (slice(36, 42), slice(42, 48)):
        pts = low[eye]
        cy = pts[:, 1].mean()
        low[eye][:, 1] = cy + (pts[:, 1] - cy) * 0.55  # narrower eye opening

    th = dict(thresholds, calibration_seconds=2.0, perclos_min_window_seconds=0)
    ext = FeatureExtractor(th, compute_pose=False, calibrate=True)
    feats = None
    for i in range(20):
        feats = ext.update(low, timestamp=float(i))  # 20s, eyes open the whole time
    assert ext.calibrated
    assert ext.effective_ear_threshold < 0.25          # adapted down to this driver
    assert feats.eyes_closed is False                  # open eyes not misread
    assert feats.perclos == 0.0                        # so no false fatigue


def test_perclos_zero_while_calibrating(thresholds):
    from tests.conftest import make_landmarks
    ext = FeatureExtractor(dict(thresholds, calibration_seconds=4.0),
                           compute_pose=False, calibrate=True)
    closed = make_landmarks(eye_open=False)
    feats = ext.update(closed, timestamp=0.0)
    # During the calibration window nothing is judged — no instant fatigue.
    assert feats.calibrating is True
    assert feats.perclos == 0.0


def test_perclos_warmup_gate(thresholds):
    from tests.conftest import make_landmarks
    ext = FeatureExtractor(dict(thresholds, perclos_min_window_seconds=12),
                           compute_pose=False, calibrate=False)
    closed = make_landmarks(eye_open=False)
    # Only a few seconds of data -> PERCLOS not trusted yet.
    early = None
    for i in range(5):
        early = ext.update(closed, timestamp=float(i))
    assert early.perclos == 0.0
    # Past the minimum window -> PERCLOS engages.
    late = None
    for i in range(5, 20):
        late = ext.update(closed, timestamp=float(i))
    assert late.perclos > 0.9


def test_perclos_window_prunes_old_samples(thresholds):
    thresholds = dict(thresholds, perclos_window_seconds=5, perclos_min_window_seconds=0)
    ext = FeatureExtractor(thresholds, compute_pose=False, calibrate=False)
    closed = make_landmarks(eye_open=False)
    open_face = make_landmarks(eye_open=True)
    # Old closed samples...
    for i in range(5):
        ext.update(closed, timestamp=float(i))
    # ...then a fresh run of open samples well past the 5s window.
    feats = None
    for i in range(100, 110):
        feats = ext.update(open_face, timestamp=float(i))
    assert feats.perclos == 0.0
