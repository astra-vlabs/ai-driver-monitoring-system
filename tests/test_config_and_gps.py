"""Tests for config env-expansion and GPS NMEA parsing."""

from __future__ import annotations

import os

from config_loader import Config, load_config
from gps.gps_reader import parse_gprmc


def test_config_get_path_nested():
    cfg = Config({"thresholds": {"ear_threshold": 0.25}})
    assert cfg.get_path("thresholds.ear_threshold") == 0.25
    assert cfg.get_path("thresholds.missing", "default") == "default"
    assert cfg.get_path("a.b.c.d", 42) == 42


def test_config_expands_env(monkeypatch, tmp_path):
    monkeypatch.setenv("MY_URL", "http://example.com")
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "notifications:\n"
        "  backend_url: \"${MY_URL}\"\n"
        "  api_key: \"${MISSING_KEY:-fallback}\"\n",
        encoding="utf-8",
    )
    cfg = load_config(cfg_file)
    assert cfg.get_path("notifications.backend_url") == "http://example.com"
    assert cfg.get_path("notifications.api_key") == "fallback"


def test_parse_valid_gprmc():
    sentence = "$GPRMC,081836,A,3751.65,S,14507.36,E,000.0,360.0,130998,011.3,E*62"
    fix = parse_gprmc(sentence)
    assert fix is not None
    # 37deg 51.65' South, 145deg 07.36' East
    assert fix["lat"] < 0  # southern hemisphere
    assert fix["lng"] > 0  # eastern hemisphere
    assert abs(fix["lat"] - -37.860833) < 1e-4
    assert abs(fix["lng"] - 145.122667) < 1e-4


def test_parse_void_gprmc_returns_none():
    void = "$GPRMC,081836,V,,,,,000.0,360.0,130998,011.3,E*00"
    assert parse_gprmc(void) is None


def test_parse_non_rmc_returns_none():
    assert parse_gprmc("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M") is None
