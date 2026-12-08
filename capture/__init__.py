"""Frame capture package."""

from .camera import CameraStream
from .selector import (
    describe_source,
    list_local_cameras,
    parse_camera_source,
    prompt_camera_source,
)

__all__ = [
    "CameraStream",
    "parse_camera_source",
    "prompt_camera_source",
    "list_local_cameras",
    "describe_source",
]
