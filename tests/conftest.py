"""Shared test fixtures and synthetic-landmark helpers.

The feature-extraction math is exercised with hand-built 68-point landmark
arrays so no camera, dlib model, or image is needed.
"""

from __future__ import annotations

import numpy as np
import pytest


def make_landmarks(eye_open: bool = True, mouth_open: bool = False) -> np.ndarray:
    """Construct a (68, 2) landmark array with controllable eyes/mouth.

    Only the indices consumed by the feature extractor are given meaningful
    positions; the rest are placed on a neutral face outline.
    """
    pts = np.zeros((68, 2), dtype=np.float64)

    # Neutral positions for jaw/nose so head-pose (if run) has sane inputs.
    pts[8] = (320, 460)     # chin
    pts[30] = (320, 300)    # nose tip
    pts[27] = (320, 240)    # nose bridge top

    v = 6.0 if eye_open else 1.0  # half eyelid gap

    # Left eye (36-41): corners 36,39; top 37,38; bottom 40,41.
    lx, ly = 250.0, 260.0
    pts[36] = (lx, ly)
    pts[39] = (lx + 30, ly)
    pts[37] = (lx + 8, ly - v)
    pts[38] = (lx + 22, ly - v)
    pts[40] = (lx + 22, ly + v)
    pts[41] = (lx + 8, ly + v)

    # Right eye (42-47).
    rx, ry = 360.0, 260.0
    pts[42] = (rx, ry)
    pts[45] = (rx + 30, ry)
    pts[43] = (rx + 8, ry - v)
    pts[44] = (rx + 22, ry - v)
    pts[46] = (rx + 22, ry + v)
    pts[47] = (rx + 8, ry + v)

    # Mouth (48-67): corners 48,54; verticals use 50/58, 51/57, 52/56.
    mx, my = 285.0, 380.0
    vt = 15.0 if mouth_open else 1.0
    pts[48] = (mx, my)
    pts[54] = (mx + 40, my)
    for top, bot, dx in ((50, 58, 12), (51, 57, 20), (52, 56, 28)):
        pts[top] = (mx + dx, my - vt)
        pts[bot] = (mx + dx, my + vt)

    return pts


@pytest.fixture
def open_face() -> np.ndarray:
    return make_landmarks(eye_open=True, mouth_open=False)


@pytest.fixture
def closed_eyes() -> np.ndarray:
    return make_landmarks(eye_open=False, mouth_open=False)


@pytest.fixture
def yawning() -> np.ndarray:
    return make_landmarks(eye_open=True, mouth_open=True)


@pytest.fixture
def thresholds() -> dict:
    return {
        "ear_threshold": 0.25,
        "ear_consec_frames": 48,
        "mar_threshold": 0.60,
        "yawn_consec_frames": 3,
        "yawn_window_seconds": 60,
        "yawn_fatigue_count": 3,
        "perclos_window_seconds": 60,
        "perclos_threshold": 0.15,
        "blink_low_rate_per_min": 8,
        "head_pitch_threshold": 25,
        "intox_erratic_threshold": 15.0,
        "intox_persist_seconds": 8.0,
    }
