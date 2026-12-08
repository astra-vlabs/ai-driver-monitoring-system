"""Camera source selection.

A camera "source" is what OpenCV's ``VideoCapture`` accepts: either an **integer
device index** (a built-in or USB webcam) or a **stream URL string** (an IP
camera — RTSP/HTTP/MJPEG).

``parse_camera_source`` is pure and unit-testable (no cv2). ``list_local_cameras``
and ``prompt_camera_source`` handle the interactive startup flow and import cv2
lazily so this module is import-safe without OpenCV.
"""

from __future__ import annotations

import logging
from typing import Callable, List, Union

logger = logging.getLogger(__name__)

Source = Union[int, str]


def parse_camera_source(value) -> Source:
    """Normalise a user/config value into a VideoCapture source.

    - ``5`` or ``"5"``               -> ``5``   (local device index)
    - ``"rtsp://host/stream"``       -> unchanged (already a URL)
    - ``"192.168.4.1:81/stream"``    -> ``"http://192.168.4.1:81/stream"``
      (a path implies an HTTP/MJPEG stream, e.g. an ESP32-CAM)
    - ``"192.168.1.10:554/live"``    -> ``"rtsp://192.168.1.10:554/live"``
      (554 is the standard RTSP port)
    - ``"192.168.1.10"``             -> ``"rtsp://192.168.1.10"`` (bare host → RTSP)
    """
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    if "://" in text:
        return text
    # Port 554 is RTSP by convention, even when a path is present.
    if ":554" in text:
        return f"rtsp://{text}"
    # A path (e.g. ".../stream") means an HTTP/MJPEG camera such as the
    # ESP32-CAM, which serves http://<ip>:81/stream.
    if "/" in text:
        return f"http://{text}"
    # A bare IP/host: default to RTSP, the most common IP-camera transport.
    return f"rtsp://{text}"


def is_ip_source(source: Source) -> bool:
    return isinstance(source, str)


def describe_source(source: Source) -> str:
    if is_ip_source(source):
        return f"IP camera ({source})"
    return f"Local camera (device index {source})"


def list_local_cameras(max_index: int = 5) -> List[int]:
    """Probe device indices ``0..max_index`` and return those that yield a frame."""
    import cv2  # lazy
    import platform

    # Probing absent indices makes OpenCV log backend warnings; quiet them.
    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_SILENT)
    except Exception:
        pass

    backend = cv2.CAP_DSHOW if platform.system() == "Windows" else cv2.CAP_ANY
    found: List[int] = []
    for index in range(max_index + 1):
        cap = cv2.VideoCapture(index, backend)
        try:
            if cap.isOpened() and cap.read()[0]:
                found.append(index)
        finally:
            cap.release()
    return found


def prompt_camera_source(
    default: Source = 0,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
) -> Source:
    """Interactively choose a camera at startup.

    Lists detected local cameras and offers an IP-camera option. Falls back to
    ``default`` on an empty entry. ``input_fn``/``print_fn`` are injectable for
    testing.
    """
    try:
        cameras = list_local_cameras()
    except Exception as exc:  # cv2 missing or probe failed — still allow manual/IP
        logger.warning("Camera probe failed: %s", exc)
        cameras = []

    print_fn("")
    print_fn("Select a camera source:")
    for pos, index in enumerate(cameras, start=1):
        print_fn(f"  [{pos}] Built-in / USB camera  (device {index})")
    print_fn("  [i] IP camera  (enter stream URL or IP address)")
    print_fn("  [m] Manual device index")
    if not cameras:
        print_fn("  (no local cameras auto-detected — use [i] or [m])")

    while True:
        try:
            choice = input_fn(f"Choice [default {default}]: ").strip().lower()

            if choice == "":
                return parse_camera_source(default)

            if choice == "i":
                url = input_fn(
                    "  IP camera URL (e.g. rtsp://user:pass@192.168.1.10:554/stream "
                    "or http://192.168.1.10:8080/video): "
                ).strip()
                if url:
                    return parse_camera_source(url)
                print_fn("  Empty URL — try again.")
                continue

            if choice == "m":
                idx = input_fn("  Device index (e.g. 0): ").strip()
                if idx.isdigit():
                    return int(idx)
                print_fn("  Not a number — try again.")
                continue

            if choice.isdigit():
                pos = int(choice)
                if 1 <= pos <= len(cameras):
                    return cameras[pos - 1]

            print_fn("  Invalid choice — try again.")
        except EOFError:
            # stdin closed (piped/non-interactive) — fall back to the default.
            print_fn("  No input available — using default camera.")
            return parse_camera_source(default)
