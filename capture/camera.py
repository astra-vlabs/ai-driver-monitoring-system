"""Frame capture module.

Reads frames from a USB/CSI camera with graceful reconnection. OpenCV is
imported lazily so importing this module never forces a cv2 dependency.
"""

from __future__ import annotations

import logging
import time
from typing import Iterator, Optional

import numpy as np

logger = logging.getLogger(__name__)


class CameraStream:
    """Managed video source with reconnect-on-failure semantics.

    ``source`` is anything OpenCV's ``VideoCapture`` accepts: an integer device
    index (built-in / USB webcam) or a stream URL string (IP camera —
    RTSP/HTTP/MJPEG).
    """

    def __init__(
        self,
        source=0,
        frame_width: int = 640,
        frame_height: int = 480,
        fps: int = 20,
        reconnect_delay_seconds: float = 2.0,
    ):
        self.source = source
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.fps = fps
        self.reconnect_delay = reconnect_delay_seconds
        self._cap = None

    @property
    def is_ip_camera(self) -> bool:
        return isinstance(self.source, str)

    @property
    def is_open(self) -> bool:
        return self._cap is not None

    def open(self) -> None:
        import cv2  # lazy

        self._cap = cv2.VideoCapture(self.source)
        # Frame geometry hints apply to local devices; IP streams dictate their
        # own resolution, so setting these is a harmless no-op there.
        if not self.is_ip_camera:
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            self._cap.set(cv2.CAP_PROP_FPS, self.fps)
        if not self._cap.isOpened():
            raise RuntimeError(f"Cannot open camera source {self.source!r}")
        logger.info("Camera source %r opened", self.source)

    def read(self) -> Optional[np.ndarray]:
        """Read one BGR frame, or ``None`` on failure."""
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok:
            return None
        return frame

    def frames(self) -> Iterator[np.ndarray]:
        """Yield frames forever, reconnecting on dropout.

        This never raises on a transient camera failure; it logs, waits, and
        reopens — satisfying the "handle camera disconnection gracefully"
        requirement.
        """
        if self._cap is None:
            self.open()
        while True:
            frame = self.read()
            if frame is None:
                logger.warning("Camera read failed; attempting reconnect in %.1fs",
                               self.reconnect_delay)
                self.release()
                time.sleep(self.reconnect_delay)
                try:
                    self.open()
                except Exception as exc:  # keep trying — vehicle may be starting
                    logger.error("Reconnect failed: %s", exc)
                    time.sleep(self.reconnect_delay)
                continue
            yield frame

    def release(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            finally:
                self._cap = None

    def __enter__(self) -> "CameraStream":
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.release()
