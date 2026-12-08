"""GPS integration module.

Polls a USB GPS module (serial NMEA) or gpsd and caches the last known fix so
incident payloads can be tagged with a location without blocking the pipeline.
Hardware libraries are imported lazily; when GPS is disabled or unavailable the
reader simply returns ``None`` and the system continues.
"""

from __future__ import annotations

import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def parse_gprmc(sentence: str) -> Optional[Dict[str, float]]:
    """Parse an NMEA ``$GPRMC`` sentence into ``{"lat":..,"lng":..}``.

    Pure and testable — no serial port required. Returns ``None`` for invalid or
    void ('V' status) fixes.
    """
    if not sentence.startswith(("$GPRMC", "$GNRMC")):
        return None
    parts = sentence.split(",")
    if len(parts) < 7 or parts[2] != "A":  # 'A' = valid fix, 'V' = void
        return None
    try:
        lat = _nmea_to_degrees(parts[3], parts[4], is_lat=True)
        lng = _nmea_to_degrees(parts[5], parts[6], is_lat=False)
    except (ValueError, IndexError):
        return None
    if lat is None or lng is None:
        return None
    return {"lat": round(lat, 6), "lng": round(lng, 6)}


def _nmea_to_degrees(raw: str, hemisphere: str, is_lat: bool) -> Optional[float]:
    if not raw:
        return None
    deg_len = 2 if is_lat else 3
    degrees = float(raw[:deg_len])
    minutes = float(raw[deg_len:])
    value = degrees + minutes / 60.0
    if hemisphere in ("S", "W"):
        value = -value
    return value


class GPSReader:
    """Caches the most recent GPS fix from a serial or gpsd source."""

    def __init__(self, config):
        g = config.get_path("gps", {})
        self.enabled = bool(g.get("enabled", False))
        self.source = g.get("source", "serial")
        self.port = g.get("port", "/dev/ttyUSB0")
        self.baud_rate = int(g.get("baud_rate", 9600))
        self._serial = None
        self._gpsd = None
        self._last_fix: Optional[Dict[str, float]] = None

    def open(self) -> None:
        if not self.enabled:
            return
        try:
            if self.source == "serial":
                import serial

                self._serial = serial.Serial(self.port, self.baud_rate, timeout=1)
            elif self.source == "gpsd":
                import gpsd

                gpsd.connect()
                self._gpsd = gpsd
        except Exception as exc:
            logger.warning("GPS open failed (%s); location tagging disabled", exc)
            self.enabled = False

    def poll(self) -> Optional[Dict[str, float]]:
        """Read a fresh fix if possible, else return the last cached one."""
        if not self.enabled:
            return self._last_fix
        try:
            if self._serial is not None:
                line = self._serial.readline().decode("ascii", errors="ignore").strip()
                fix = parse_gprmc(line)
                if fix:
                    self._last_fix = fix
            elif self._gpsd is not None:
                packet = self._gpsd.get_current()
                if packet.mode >= 2:
                    self._last_fix = {
                        "lat": round(packet.lat, 6),
                        "lng": round(packet.lon, 6),
                    }
        except Exception as exc:
            logger.debug("GPS poll error: %s", exc)
        return self._last_fix

    @property
    def last_fix(self) -> Optional[Dict[str, float]]:
        return self._last_fix

    def close(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            finally:
                self._serial = None
