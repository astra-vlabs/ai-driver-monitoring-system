"""Face + 68-landmark detection wrapper around dlib.

Kept thin and lazily-imported so the rest of the pipeline (and the test suite)
does not require dlib unless a real detector is actually instantiated.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import numpy as np


class FaceDetector:
    """Detects the primary (largest) face and returns its 68 landmarks."""

    def __init__(self, landmark_model_path: str, upsample: int = 0):
        import dlib  # lazy: heavy native dependency

        model = Path(landmark_model_path)
        if not model.exists():
            raise FileNotFoundError(
                f"dlib landmark model not found: {model}. Download "
                "shape_predictor_68_face_landmarks.dat into assets/."
            )
        self._dlib = dlib
        self._detector = dlib.get_frontal_face_detector()
        self._predictor = dlib.shape_predictor(str(model))
        self._upsample = upsample

    @staticmethod
    def _shape_to_np(shape) -> np.ndarray:
        return np.array([(shape.part(i).x, shape.part(i).y) for i in range(68)],
                        dtype=np.float64)

    def detect(self, gray_frame: np.ndarray) -> Optional[np.ndarray]:
        """Return a (68, 2) landmark array for the largest face, or ``None``.

        ``gray_frame`` should be an 8-bit single-channel image.
        """
        rects = self._detector(gray_frame, self._upsample)
        if not rects:
            return None
        # Choose the largest detected face (closest to the camera).
        rect = max(rects, key=lambda r: r.width() * r.height())
        shape = self._predictor(gray_frame, rect)
        return self._shape_to_np(shape)

    def detect_all(self, gray_frame: np.ndarray) -> List[np.ndarray]:
        """Return landmarks for every detected face."""
        rects = self._detector(gray_frame, self._upsample)
        return [self._shape_to_np(self._predictor(gray_frame, r)) for r in rects]
