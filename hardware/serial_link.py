"""Serial link to the ESP32 + SIM800L emergency-alert microcontroller.

The firmware (`SIM800L_Emergency_Alert_System.ino`) runs its USB serial at
115200 baud and, in its main loop, waits for the exact line ``ALERT`` (newline
terminated, case-insensitive). On receiving it, the board rings the buzzer,
places a phone call, and — if the call fails — sends an SMS. This module is the
Python side that opens the chosen COM port and writes that ``ALERT`` command when
fatigue or intoxication is detected.

``pyserial`` is imported lazily so the module stays import-safe (and testable)
without the library or hardware present; a ``transport`` can be injected for
tests.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, List, Optional

logger = logging.getLogger(__name__)

DEFAULT_BAUD = 115200                 # matches Serial.begin(115200) in the sketch
DEFAULT_ALERT_COMMAND = "ALERT"       # the exact token the firmware waits for


def list_serial_ports() -> List[dict]:
    """Return available serial ports as ``[{"device", "description"}]``.

    Empty if pyserial is unavailable or no ports are present.
    """
    try:
        from serial.tools import list_ports
    except Exception as exc:  # pragma: no cover - environment dependent
        logger.warning("pyserial not available: %s", exc)
        return []
    ports = []
    for p in list_ports.comports():
        ports.append({"device": p.device, "description": p.description or ""})
    return ports


class SerialAlertLink:
    """Owns the serial connection and sends the ``ALERT`` command on demand.

    ``send_alert`` is rate-limited (the firmware's call+SMS cycle takes ~15–30s,
    so re-triggering mid-cycle is pointless) and reconnects on write failure.
    """

    def __init__(
        self,
        port: str,
        baud: int = DEFAULT_BAUD,
        alert_command: str = DEFAULT_ALERT_COMMAND,
        min_seconds_between_alerts: float = 15.0,
        write_timeout: float = 2.0,
        reset_settle_seconds: float = 0.5,
        transport=None,
    ):
        self.port = port
        self.baud = baud
        self.alert_command = alert_command
        self.min_gap = float(min_seconds_between_alerts)
        self.write_timeout = write_timeout
        self.reset_settle_seconds = reset_settle_seconds
        self._serial = transport          # injectable for tests; else set by open()
        self._last_alert_ts: Optional[float] = None

    # --- connection ---------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self._serial is not None and getattr(self._serial, "is_open", True)

    def open(self) -> None:
        """Open the serial port. Raises on failure (caller decides how to react)."""
        import serial  # lazy

        self._serial = serial.Serial(
            self.port, self.baud, timeout=1, write_timeout=self.write_timeout
        )
        # Opening the port toggles DTR and resets the ESP32; give its setup()
        # (which itself delays 3s) a brief head start before we rely on it.
        time.sleep(self.reset_settle_seconds)
        logger.info("Serial link open on %s @ %d baud", self.port, self.baud)

    def reconnect(self) -> bool:
        """Best-effort reopen; returns True on success."""
        self.close()
        try:
            self.open()
            return True
        except Exception as exc:
            logger.error("Serial reconnect to %s failed: %s", self.port, exc)
            return False

    # --- the one thing the hardware is waiting for --------------------------
    def send_alert(self, timestamp: Optional[float] = None) -> bool:
        """Write the ``ALERT`` command to the microcontroller.

        Returns True only if the bytes were actually sent (False if rate-limited
        or the write failed). Rate-limited by ``min_seconds_between_alerts``.
        """
        now = time.time() if timestamp is None else timestamp
        if self._last_alert_ts is not None and (now - self._last_alert_ts) < self.min_gap:
            return False

        if not self._write_command():
            # One reconnect attempt, then retry — covers a cable re-plug.
            if not self.reconnect() or not self._write_command():
                return False

        self._last_alert_ts = now
        logger.warning("Sent %r to microcontroller on %s", self.alert_command, self.port)
        return True

    def _write_command(self) -> bool:
        if not self.connected:
            logger.warning("Serial not connected (%s); cannot send ALERT", self.port)
            return False
        try:
            self._serial.write((self.alert_command + "\n").encode("ascii"))
            flush = getattr(self._serial, "flush", None)
            if callable(flush):
                flush()
            return True
        except Exception as exc:
            logger.error("Serial write failed on %s: %s", self.port, exc)
            return False

    def close(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
            finally:
                self._serial = None

    def status(self) -> dict:
        return {"port": self.port, "baud": self.baud, "connected": self.connected}


# --- interactive startup selection (mirrors the camera selector) -----------
def prompt_serial_port(
    default: Optional[str] = None,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
) -> Optional[str]:
    """Interactively choose a COM port at startup.

    Returns the chosen device string, or ``None`` to run without hardware.
    Shows the todo.md error text when no ports are found.
    """
    while True:
        ports = list_serial_ports()
        print_fn("")
        print_fn("Select the microcontroller COM port:")
        for pos, p in enumerate(ports, start=1):
            desc = f"  ({p['description']})" if p["description"] else ""
            print_fn(f"  [{pos}] {p['device']}{desc}")
        if not ports:
            # Exact message required by todo.md.
            print_fn("  No hardware detected. Please connect the device and try again.")
        print_fn("  [r] Refresh list")
        print_fn("  [m] Enter port name manually")
        print_fn("  [s] Skip (run without hardware alerts)")

        try:
            choice = input_fn(f"Choice{f' [default {default}]' if default else ''}: ").strip()
        except EOFError:
            return default

        if choice == "" and default:
            return default
        low = choice.lower()
        if low == "r":
            continue
        if low == "s":
            return None
        if low == "m":
            manual = input_fn("  Port (e.g. COM3 or /dev/ttyUSB0): ").strip()
            if manual:
                return manual
            continue
        if choice.isdigit():
            idx = int(choice)
            if 1 <= idx <= len(ports):
                return ports[idx - 1]["device"]
        print_fn("  Invalid choice — try again.")
