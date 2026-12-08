"""Tests for the rule-based classifier."""

from __future__ import annotations

from detection.feature_extractor import Features
from inference.rule_engine import RuleEngine
from inference.state import DriverState


def _features(**overrides) -> Features:
    base = dict(
        ear=0.35,
        mar=0.1,
        perclos=0.0,
        blink_rate=16,
        yawn_count=0,
        head_pitch=0.0,
        head_yaw=0.0,
        head_roll=0.0,
        head_movement=0.0,
        eyes_closed=False,
    )
    base.update(overrides)
    return Features(**base)


def test_normal_state(thresholds):
    engine = RuleEngine(thresholds)
    assert engine.classify(_features()).state == DriverState.NORMAL


def test_high_perclos_triggers_fatigue(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(perclos=0.5))
    assert result.state == DriverState.FATIGUE_ALERT
    assert "perclos" in result.reasons


def test_head_drop_triggers_fatigue(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(head_pitch=30))
    assert result.state == DriverState.FATIGUE_ALERT


def test_repeated_yawns_trigger_fatigue(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(yawn_count=3))
    assert result.state == DriverState.FATIGUE_ALERT


def test_single_yawn_is_only_a_warning(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(yawn_count=1))
    assert result.state == DriverState.DROWSY_WARNING


def test_erratic_head_movement_triggers_intoxication(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(head_movement=20))
    assert result.state == DriverState.INTOXICATION_SUSPECTED
    assert result.confidence >= 0.6


def test_intoxication_takes_priority_over_fatigue(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(head_movement=20, perclos=0.9))
    assert result.state == DriverState.INTOXICATION_SUSPECTED


def test_low_blink_rate_is_a_warning(thresholds):
    engine = RuleEngine(thresholds)
    result = engine.classify(_features(blink_rate=4))
    assert result.state == DriverState.DROWSY_WARNING
