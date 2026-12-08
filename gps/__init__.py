"""GPS integration package."""

from .gps_reader import GPSReader, parse_gprmc

__all__ = ["GPSReader", "parse_gprmc"]
