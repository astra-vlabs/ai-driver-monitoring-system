"""Microcontroller hardware integration (ESP32 + SIM800L over serial)."""

from .serial_link import (
    DEFAULT_ALERT_COMMAND,
    DEFAULT_BAUD,
    SerialAlertLink,
    list_serial_ports,
    prompt_serial_port,
)

__all__ = [
    "SerialAlertLink",
    "list_serial_ports",
    "prompt_serial_port",
    "DEFAULT_ALERT_COMMAND",
    "DEFAULT_BAUD",
]
