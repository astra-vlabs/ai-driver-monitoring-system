"""Driver-state definitions shared across the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict


class DriverState(str, Enum):
    """Classification produced by the inference engine.

    Inherits from ``str`` so values serialise directly to JSON / the API.
    """

    NORMAL = "NORMAL"
    DROWSY_WARNING = "DROWSY_WARNING"
    FATIGUE_ALERT = "FATIGUE_ALERT"
    INTOXICATION_SUSPECTED = "INTOXICATION_SUSPECTED"
    DRIVER_ABSENT = "DRIVER_ABSENT"


# Ordinal severity — used to debounce and escalate alerts.
STATE_SEVERITY: Dict[DriverState, int] = {
    DriverState.NORMAL: 0,
    DriverState.DRIVER_ABSENT: 1,
    DriverState.DROWSY_WARNING: 1,
    DriverState.FATIGUE_ALERT: 2,
    DriverState.INTOXICATION_SUSPECTED: 3,
}


@dataclass
class Classification:
    """Result of a single inference step."""

    state: DriverState
    confidence: float = 1.0
    reasons: Dict[str, float] = field(default_factory=dict)

    @property
    def severity(self) -> int:
        return STATE_SEVERITY.get(self.state, 0)
