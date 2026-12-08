"""Tests for camera source parsing and the interactive selector (no cv2)."""

from __future__ import annotations

from capture.selector import (
    describe_source,
    is_ip_source,
    parse_camera_source,
    prompt_camera_source,
)


def test_parse_int_index():
    assert parse_camera_source(0) == 0
    assert parse_camera_source("2") == 2


def test_parse_full_url_is_unchanged():
    url = "rtsp://user:pass@192.168.1.10:554/stream"
    assert parse_camera_source(url) == url
    assert parse_camera_source("http://192.168.1.10:8080/video") == \
        "http://192.168.1.10:8080/video"


def test_parse_bare_ip_defaults_to_rtsp():
    assert parse_camera_source("192.168.1.10") == "rtsp://192.168.1.10"
    assert parse_camera_source("192.168.1.10:554") == "rtsp://192.168.1.10:554"


def test_parse_esp32cam_stream_without_scheme_becomes_http():
    # An ESP32-CAM serves MJPEG at http://<ip>:81/stream. Pasting it without the
    # scheme must NOT be turned into rtsp:// or the stream fails to open.
    assert parse_camera_source("192.168.43.100:81/stream") == \
        "http://192.168.43.100:81/stream"
    assert parse_camera_source("192.168.4.1/stream") == "http://192.168.4.1/stream"


def test_parse_rtsp_port_wins_over_path_rule():
    assert parse_camera_source("192.168.1.10:554/live") == \
        "rtsp://192.168.1.10:554/live"


def test_is_ip_and_describe():
    assert is_ip_source("rtsp://x") is True
    assert is_ip_source(0) is False
    assert "device index 1" in describe_source(1)
    assert "IP camera" in describe_source("rtsp://x")


def _selector(monkeypatch, cameras, answers):
    """Run prompt_camera_source with a fake camera list and scripted input."""
    monkeypatch.setattr("capture.selector.list_local_cameras", lambda *a, **k: cameras)
    it = iter(answers)
    return prompt_camera_source(
        default=0,
        input_fn=lambda _prompt: next(it),
        print_fn=lambda *_a, **_k: None,
    )


def test_prompt_empty_returns_default(monkeypatch):
    assert _selector(monkeypatch, [0, 1], [""]) == 0


def test_prompt_selects_detected_camera(monkeypatch):
    # Menu lists device 2 and 4 as options [1] and [2]; choosing "2" -> device 4.
    assert _selector(monkeypatch, [2, 4], ["2"]) == 4


def test_prompt_ip_camera(monkeypatch):
    source = _selector(monkeypatch, [0], ["i", "rtsp://192.168.1.50:554/live"])
    assert source == "rtsp://192.168.1.50:554/live"


def test_prompt_ip_bare_ip_becomes_rtsp(monkeypatch):
    assert _selector(monkeypatch, [], ["i", "10.0.0.5"]) == "rtsp://10.0.0.5"


def test_prompt_manual_index(monkeypatch):
    assert _selector(monkeypatch, [], ["m", "3"]) == 3


def test_prompt_retries_on_invalid_then_succeeds(monkeypatch):
    # "9" is out of range, then blank falls back to default 0.
    assert _selector(monkeypatch, [0, 1], ["9", ""]) == 0
