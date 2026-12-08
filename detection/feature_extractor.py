"""Feature extraction from 68-point facial landmarks.

The pure geometric functions (``eye_aspect_ratio``, ``mouth_aspect_ratio``,
``estimate_head_pose``) operate on plain numpy arrays and have no hardware
dependencies, so they are unit-testable in isolation. The :class:`FeatureExtractor`
adds the rolling-window state (PERCLOS, blink rate, yawn frequency, head-movement
variance) that the per-frame math cannot capture on its own.

Landmark indexing follows the dlib 68-point model:
    left eye   36-41       right eye  42-47
    mouth      48-67       nose 27-35, jaw 0-16
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Optional, Tuple

import numpy as np

# --- dlib 68-point landmark regions -------------------------------------------
LEFT_EYE = slice(36, 42)
RIGHT_EYE = slice(42, 48)
MOUTH = slice(48, 68)

# Absolute indices used for the head-pose PnP solve.
NOSE_TIP = 30
CHIN = 8
LEFT_EYE_CORNER = 36
RIGHT_EYE_CORNER = 45
LEFT_MOUTH_CORNER = 48
RIGHT_MOUTH_CORNER = 54


@dataclass
class Features:
    """Numerical feature vector consumed by the inference engine."""

    ear: float                     # eye aspect ratio (average of both eyes)
    mar: float                     # mouth aspect ratio
    perclos: float                 # fraction of window with eyes closed [0, 1]
    blink_rate: float              # blinks per minute (rolling)
    yawn_count: int                # yawns within the rolling window
    head_pitch: float              # degrees (nod, +down)
    head_yaw: float                # degrees (turn)
    head_roll: float               # degrees (tilt)
    head_movement: float           # erratic-movement score (angular variance)
    eyes_closed: bool = False
    calibrating: bool = False       # still learning the driver's open-eye baseline
    pose_ready: bool = False        # enough pose samples for head signals to be trusted

    def to_vector(self) -> np.ndarray:
        """Ordered vector for an ML classifier (Option B/C)."""
        return np.array(
            [
                self.ear,
                self.mar,
                self.perclos,
                self.blink_rate,
                self.head_pitch,
                self.head_yaw,
                self.head_roll,
            ],
            dtype=np.float64,
        )


def _euclidean(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))


def eye_aspect_ratio(eye: np.ndarray) -> float:
    """EAR for a single eye given its 6 landmark points (p1..p6).

    ``EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)``
    """
    if eye.shape[0] != 6:
        raise ValueError("eye_aspect_ratio expects exactly 6 points")
    vertical = _euclidean(eye[1], eye[5]) + _euclidean(eye[2], eye[4])
    horizontal = 2.0 * _euclidean(eye[0], eye[3])
    if horizontal == 0.0:
        return 0.0
    return vertical / horizontal


def mouth_aspect_ratio(landmarks: np.ndarray) -> float:
    """MAR from the full landmark set using inner/outer mouth points.

    Averages three vertical mouth openings over the mouth width.
    """
    vertical = (
        _euclidean(landmarks[50], landmarks[58])
        + _euclidean(landmarks[51], landmarks[57])
        + _euclidean(landmarks[52], landmarks[56])
    )
    horizontal = 2.0 * _euclidean(landmarks[48], landmarks[54])
    if horizontal == 0.0:
        return 0.0
    return vertical / horizontal


def average_ear(landmarks: np.ndarray) -> float:
    """Mean EAR across both eyes."""
    return 0.5 * (
        eye_aspect_ratio(landmarks[LEFT_EYE]) + eye_aspect_ratio(landmarks[RIGHT_EYE])
    )


# Canonical 3D model of the six reference points (arbitrary units, nose at origin).
_MODEL_POINTS_3D = np.array(
    [
        (0.0, 0.0, 0.0),          # nose tip
        (0.0, -330.0, -65.0),     # chin
        (-225.0, 170.0, -135.0),  # left eye left corner
        (225.0, 170.0, -135.0),   # right eye right corner
        (-150.0, -150.0, -125.0), # left mouth corner
        (150.0, -150.0, -125.0),  # right mouth corner
    ],
    dtype=np.float64,
)


def estimate_head_pose(
    landmarks: np.ndarray, frame_size: Tuple[int, int]
) -> Tuple[float, float, float]:
    """Estimate (pitch, yaw, roll) in degrees via 3D-to-2D PnP projection.

    Requires OpenCV; imported lazily so unit tests that only exercise EAR/MAR do
    not need cv2 installed. Returns ``(0, 0, 0)`` if the solve fails.
    """
    import cv2  # lazy: heavy dependency, only needed for pose

    image_points = np.array(
        [
            landmarks[NOSE_TIP],
            landmarks[CHIN],
            landmarks[LEFT_EYE_CORNER],
            landmarks[RIGHT_EYE_CORNER],
            landmarks[LEFT_MOUTH_CORNER],
            landmarks[RIGHT_MOUTH_CORNER],
        ],
        dtype=np.float64,
    )

    width, height = frame_size
    focal_length = float(width)
    center = (width / 2.0, height / 2.0)
    camera_matrix = np.array(
        [
            [focal_length, 0, center[0]],
            [0, focal_length, center[1]],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1))  # assume no lens distortion

    ok, rotation_vec, _ = cv2.solvePnP(
        _MODEL_POINTS_3D, image_points, camera_matrix, dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not ok:
        return 0.0, 0.0, 0.0

    rotation_mat, _ = cv2.Rodrigues(rotation_vec)
    # Decompose to Euler angles.
    sy = float(np.sqrt(rotation_mat[0, 0] ** 2 + rotation_mat[1, 0] ** 2))
    if sy > 1e-6:
        pitch = np.degrees(np.arctan2(rotation_mat[2, 1], rotation_mat[2, 2]))
        yaw = np.degrees(np.arctan2(-rotation_mat[2, 0], sy))
        roll = np.degrees(np.arctan2(rotation_mat[1, 0], rotation_mat[0, 0]))
    else:  # gimbal lock
        pitch = np.degrees(np.arctan2(-rotation_mat[1, 2], rotation_mat[1, 1]))
        yaw = np.degrees(np.arctan2(-rotation_mat[2, 0], sy))
        roll = 0.0
    return float(pitch), float(yaw), float(roll)


class FeatureExtractor:
    """Stateful extractor that turns a stream of landmark frames into features.

    Maintains rolling windows keyed by timestamp so PERCLOS, blink rate and yawn
    frequency reflect the configured time windows rather than a single frame.
    """

    def __init__(self, thresholds: dict, compute_pose: bool = True,
                 calibrate: bool = True):
        t = thresholds
        self.ear_threshold = float(t.get("ear_threshold", 0.25))
        self.mar_threshold = float(t.get("mar_threshold", 0.60))
        self.perclos_window = float(t.get("perclos_window_seconds", 60))
        self.yawn_window = float(t.get("yawn_window_seconds", 60))
        self.yawn_consec_frames = int(t.get("yawn_consec_frames", 20))
        self.compute_pose = compute_pose

        # --- per-driver EAR calibration ---
        # Absolute EAR thresholds don't generalise across faces/cameras (a person
        # whose open-eye EAR is 0.22 would look permanently "asleep" at 0.25). So
        # we learn the driver's own open-eye baseline for the first few seconds
        # and set the closed-eye threshold as a fraction of it.
        self.calibrate = calibrate
        self.calibration_seconds = float(t.get("calibration_seconds", 4.0))
        self.ear_closed_ratio = float(t.get("ear_closed_ratio", 0.72))
        # PERCLOS is meaningless until the window holds enough real data.
        self.perclos_min_window = float(t.get("perclos_min_window_seconds", 12.0))
        # Head-pose signals are noisy; ignore them until we have enough samples.
        self.pose_min_samples = int(t.get("pose_min_samples", 20))

        self._calib_start: Optional[float] = None
        self._calib_ears: list = []
        self._calibrated = not calibrate      # if disabled, treat as ready
        self._eff_ear_threshold = self.ear_threshold

        # (timestamp, eyes_closed) samples for PERCLOS.
        self._closure_window: Deque[Tuple[float, bool]] = deque()
        # Blink and yawn event timestamps.
        self._blink_times: Deque[float] = deque()
        self._yawn_times: Deque[float] = deque()
        # Head-angle history for erratic-movement variance.
        self._pose_history: Deque[Tuple[float, float, float, float]] = deque()
        self._pose_window = 3.0  # seconds

        # Transient counters for event detection.
        self._eye_closed_frames = 0
        self._prev_eyes_closed = False
        self._mouth_open_frames = 0
        self._yawn_in_progress = False

    def reset(self) -> None:
        self._closure_window.clear()
        self._blink_times.clear()
        self._yawn_times.clear()
        self._pose_history.clear()
        self._eye_closed_frames = 0
        self._prev_eyes_closed = False
        self._mouth_open_frames = 0
        self._yawn_in_progress = False
        self._calib_start = None
        self._calib_ears = []
        self._calibrated = not self.calibrate
        self._eff_ear_threshold = self.ear_threshold

    @property
    def effective_ear_threshold(self) -> float:
        return self._eff_ear_threshold

    @property
    def calibrated(self) -> bool:
        return self._calibrated

    def _update_calibration(self, ear: float, timestamp: float) -> bool:
        """Learn the open-eye EAR baseline. Returns True while still calibrating.

        Assumes the driver's eyes are mostly open during the first few seconds.
        """
        if self._calibrated:
            return False
        if self._calib_start is None:
            self._calib_start = timestamp
        # Only collect plausibly-open samples (ignore momentary blinks).
        if ear > self.ear_threshold * 0.6:
            self._calib_ears.append(ear)
        if (timestamp - self._calib_start) >= self.calibration_seconds \
                and len(self._calib_ears) >= 5:
            baseline = float(np.median(self._calib_ears))
            # Closed threshold = a fraction of the driver's own open-eye EAR,
            # clamped to a sane band so a bad calibration can't run wild.
            self._eff_ear_threshold = min(0.32, max(0.15,
                                                    baseline * self.ear_closed_ratio))
            self._calibrated = True
            return False
        return True  # still calibrating

    def _prune(self, window: Deque, now: float, span: float) -> None:
        while window and (now - self._ts(window[0])) > span:
            window.popleft()

    @staticmethod
    def _ts(item) -> float:
        return item[0] if isinstance(item, tuple) else item

    def update(
        self,
        landmarks: np.ndarray,
        timestamp: float,
        frame_size: Tuple[int, int] = (640, 480),
    ) -> Features:
        """Ingest one landmark frame and return the current feature snapshot."""
        ear = average_ear(landmarks)
        mar = mouth_aspect_ratio(landmarks)

        # Learn the driver's open-eye baseline before judging anything.
        calibrating = self._update_calibration(ear, timestamp)
        eyes_closed = (not calibrating) and ear < self._eff_ear_threshold

        # --- PERCLOS: fraction of window with eyes closed ---
        self._closure_window.append((timestamp, eyes_closed))
        self._prune(self._closure_window, timestamp, self.perclos_window)
        closed = sum(1 for _, c in self._closure_window if c)
        # Only trust PERCLOS once calibrated AND the window spans enough time —
        # otherwise a couple of frames could read as "100% closed".
        window_span = (self._closure_window[-1][0] - self._closure_window[0][0]
                       if len(self._closure_window) > 1 else 0.0)
        perclos_ready = (not calibrating) and window_span >= self.perclos_min_window
        perclos = (closed / len(self._closure_window)
                   if (perclos_ready and self._closure_window) else 0.0)

        # --- Blink detection: closed -> open transition counts one blink ---
        if eyes_closed:
            self._eye_closed_frames += 1
        else:
            if self._prev_eyes_closed and self._eye_closed_frames >= 1:
                self._blink_times.append(timestamp)
            self._eye_closed_frames = 0
        self._prev_eyes_closed = eyes_closed
        self._prune(self._blink_times, timestamp, 60.0)
        blink_rate = float(len(self._blink_times))  # blinks in the last minute

        # --- Yawn detection: sustained mouth opening counts one yawn ---
        if mar > self.mar_threshold:
            self._mouth_open_frames += 1
            if (
                not self._yawn_in_progress
                and self._mouth_open_frames >= self.yawn_consec_frames
            ):
                self._yawn_times.append(timestamp)
                self._yawn_in_progress = True
        else:
            self._mouth_open_frames = 0
            self._yawn_in_progress = False
        self._prune(self._yawn_times, timestamp, self.yawn_window)
        yawn_count = len(self._yawn_times)

        # --- Head pose + erratic-movement score ---
        raw_pitch = raw_yaw = raw_roll = 0.0
        if self.compute_pose:
            try:
                raw_pitch, raw_yaw, raw_roll = estimate_head_pose(landmarks, frame_size)
            except Exception:
                # Pose is best-effort; never let it break the pipeline.
                raw_pitch = raw_yaw = raw_roll = 0.0
        self._pose_history.append((timestamp, raw_pitch, raw_yaw, raw_roll))
        self._prune(self._pose_history, timestamp, self._pose_window)

        # Monocular head pose is jittery; only expose it once we have enough
        # samples in the window, otherwise transient garbage looks like a head
        # drop (fatigue) or erratic movement (intoxication).
        pose_ready = self.compute_pose and len(self._pose_history) >= self.pose_min_samples
        if pose_ready:
            pitch, yaw, roll = raw_pitch, raw_yaw, raw_roll
            head_movement = self._movement_score()
        else:
            pitch = yaw = roll = 0.0
            head_movement = 0.0

        return Features(
            ear=ear,
            mar=mar,
            perclos=perclos,
            blink_rate=blink_rate,
            yawn_count=yawn_count,
            head_pitch=pitch,
            head_yaw=yaw,
            head_roll=roll,
            head_movement=head_movement,
            eyes_closed=eyes_closed,
            calibrating=calibrating,
            pose_ready=pose_ready,
        )

    def _movement_score(self) -> float:
        """Std-dev of recent head angles — a proxy for erratic movement."""
        if len(self._pose_history) < 2:
            return 0.0
        angles = np.array([[p, y, r] for _, p, y, r in self._pose_history])
        return float(np.sum(np.std(angles, axis=0)))
