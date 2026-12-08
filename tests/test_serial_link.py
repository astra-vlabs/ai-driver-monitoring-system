"""Tests for the serial ALERT link to the SIM800L microcontroller.

The firmware waits for the exact line ``ALERT\\n`` — these tests pin that
contract, plus rate-limiting, reconnect, and the startup port selection.
"""

from __future__ import annotations

from hardware.serial_link import SerialAlertLink, prompt_serial_port


class FakeSerial:
    """Stand-in for pyserial's Serial object."""

    def __init__(self, fail: bool = False):
        self.is_open = True
        self.written: list[bytes] = []
        self.flushed = 0
        self.fail = fail

    def write(self, data: bytes) -> int:
        if self.fail:
            raise IOError("write boom")
        self.written.append(data)
        return len(data)

    def flush(self) -> None:
        self.flushed += 1

    def close(self) -> None:
        self.is_open = False


def test_send_alert_writes_exact_command():
    fake = FakeSerial()
    link = SerialAlertLink("COM_TEST", transport=fake)
    assert link.send_alert(timestamp=0.0) is True
    # This is exactly what the .ino's readStringUntil('\n')+trim expects.
    assert fake.written == [b"ALERT\n"]
    assert fake.flushed == 1


def test_custom_alert_command():
    fake = FakeSerial()
    link = SerialAlertLink("COM_TEST", alert_command="WAKE", transport=fake)
    link.send_alert(timestamp=0.0)
    assert fake.written == [b"WAKE\n"]


def test_rate_limiting():
    fake = FakeSerial()
    link = SerialAlertLink("COM_TEST", min_seconds_between_alerts=15.0, transport=fake)
    assert link.send_alert(timestamp=100.0) is True
    # Within the window -> suppressed, nothing written.
    assert link.send_alert(timestamp=110.0) is False
    assert len(fake.written) == 1
    # After the window -> sends again.
    assert link.send_alert(timestamp=116.0) is True
    assert len(fake.written) == 2


def test_connected_property():
    fake = FakeSerial()
    link = SerialAlertLink("COM_TEST", transport=fake)
    assert link.connected is True
    link.close()
    assert link.connected is False
    assert SerialAlertLink("COM_TEST").connected is False  # no transport


def test_write_failure_triggers_reconnect_and_retry(monkeypatch):
    failing = FakeSerial(fail=True)
    good = FakeSerial()
    link = SerialAlertLink("COM_TEST", transport=failing)

    def fake_reconnect():
        link._serial = good
        return True

    monkeypatch.setattr(link, "reconnect", fake_reconnect)
    assert link.send_alert(timestamp=0.0) is True
    assert good.written == [b"ALERT\n"]


def test_write_failure_without_reconnect_returns_false(monkeypatch):
    link = SerialAlertLink("COM_TEST", transport=FakeSerial(fail=True))
    monkeypatch.setattr(link, "reconnect", lambda: False)
    assert link.send_alert(timestamp=0.0) is False


def test_status_dict():
    link = SerialAlertLink("COM7", baud=115200, transport=FakeSerial())
    st = link.status()
    assert st == {"port": "COM7", "baud": 115200, "connected": True}


# --- interactive port selection ---
def _prompt(monkeypatch, ports, answers):
    monkeypatch.setattr("hardware.serial_link.list_serial_ports", lambda: ports)
    it = iter(answers)
    return prompt_serial_port(
        input_fn=lambda _p: next(it),
        print_fn=lambda *_a, **_k: None,
    )


def test_prompt_selects_port_by_number(monkeypatch):
    ports = [{"device": "COM9", "description": "USB"},
             {"device": "COM12", "description": "CP210x UART"}]
    assert _prompt(monkeypatch, ports, ["2"]) == "COM12"


def test_prompt_manual_entry(monkeypatch):
    assert _prompt(monkeypatch, [], ["m", "/dev/ttyUSB0"]) == "/dev/ttyUSB0"


def test_prompt_skip_returns_none(monkeypatch):
    assert _prompt(monkeypatch, [{"device": "COM9", "description": ""}], ["s"]) is None


def test_prompt_eof_returns_default(monkeypatch):
    monkeypatch.setattr("hardware.serial_link.list_serial_ports", lambda: [])
    result = prompt_serial_port(
        default="COM3",
        input_fn=lambda _p: (_ for _ in ()).throw(EOFError()),
        print_fn=lambda *_a, **_k: None,
    )
    assert result == "COM3"
