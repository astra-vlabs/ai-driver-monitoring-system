"""In-vehicle alert module: audible alarm + offline text-to-speech.

Tiered by driver state severity and debounced so the same alert does not fire on
every frame. Audio backends (pygame, pyttsx3) are imported lazily and failures
degrade to logging — an alert subsystem must never crash the monitoring loop.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from inference.state import DriverState

logger = logging.getLogger(__name__)


# Voice scripts per state (offline TTS).
VOICE_MESSAGES = {
    DriverState.DROWSY_WARNING: "Warning: You appear to be drowsy. Please stay alert.",
    DriverState.FATIGUE_ALERT: "Alert: Fatigue detected. Please pull over and rest.",
    DriverState.INTOXICATION_SUSPECTED: "Critical: Danger detected. Stop driving immediately.",
    DriverState.DRIVER_ABSENT: "Warning: Driver not detected. Please face the camera.",
}


@dataclass
class _AlertLevel:
    beep: bool
    alarm: bool
    speak: bool


# Level 1 warning = short beep; Level 2 = continuous alarm + voice;
# Level 3 critical = alarm + repeated voice.
_LEVELS = {
    DriverState.DROWSY_WARNING: _AlertLevel(beep=True, alarm=False, speak=False),
    DriverState.FATIGUE_ALERT: _AlertLevel(beep=False, alarm=True, speak=True),
    DriverState.INTOXICATION_SUSPECTED: _AlertLevel(beep=False, alarm=True, speak=True),
    DriverState.DRIVER_ABSENT: _AlertLevel(beep=True, alarm=False, speak=True),
}


class AlertManager:
    """Plays local alerts, with graceful fallback when audio is unavailable."""

    def __init__(
        self,
        alarm_sound_path: str,
        voice_enabled: bool = True,
        voice_rate: int = 150,
        min_seconds_between_alerts: float = 5.0,
    ):
        self.alarm_sound_path = alarm_sound_path
        self.voice_enabled = voice_enabled
        self.voice_rate = voice_rate
        self.debounce = min_seconds_between_alerts

        self._last_alert_ts: float = -1e9
        self._last_state: Optional[DriverState] = None
        self._mixer = None
        self._tts = None
        self._init_audio()

    def _init_audio(self) -> None:
        try:
            import pygame

            pygame.mixer.init()
            self._mixer = pygame.mixer
        except Exception as exc:  # no audio device / not installed
            logger.warning("Audio alarm unavailable: %s", exc)
        if self.voice_enabled:
            try:
                import pyttsx3

                self._tts = pyttsx3.init()
                self._tts.setProperty("rate", self.voice_rate)
            except Exception as exc:
                logger.warning("TTS unavailable: %s", exc)

    def trigger(self, state: DriverState, timestamp: float) -> bool:
        """Fire the alert appropriate for ``state``.

        Returns ``True`` if an alert was emitted, ``False`` if debounced/normal.
        """
        if state in (DriverState.NORMAL,):
            self._last_state = state
            return False

        # Debounce repeats of the same state; always allow escalation.
        same_state = state == self._last_state
        if same_state and (timestamp - self._last_alert_ts) < self.debounce:
            return False

        level = _LEVELS.get(state)
        if level is None:
            return False

        if level.beep:
            self._play_beep()
        if level.alarm:
            self._play_alarm()
        if level.speak and self.voice_enabled:
            self._speak(VOICE_MESSAGES.get(state, ""))

        self._last_alert_ts = timestamp
        self._last_state = state
        logger.info("ALERT [%s] fired", state.value)
        return True

    # --- audio primitives (all best-effort) ---
    def _play_alarm(self) -> None:
        if self._mixer is None:
            logger.info("(alarm sound suppressed — no mixer)")
            return
        try:
            # pygame.mixer.Sound handles WAV/OGG; MP3 must go through the
            # streaming music channel instead.
            if self.alarm_sound_path.lower().endswith(".mp3"):
                self._mixer.music.load(self.alarm_sound_path)
                self._mixer.music.play()
            else:
                sound = self._mixer.Sound(self.alarm_sound_path)
                sound.play()
        except Exception as exc:
            logger.warning("Could not play alarm: %s", exc)

    def _play_beep(self) -> None:
        # Reuse the alarm asset briefly; a dedicated short beep can replace this.
        self._play_alarm()

    def _speak(self, text: str) -> None:
        if not text or self._tts is None:
            return
        try:
            self._tts.say(text)
            self._tts.runAndWait()
        except Exception as exc:
            logger.warning("TTS failed: %s", exc)

    def stop(self) -> None:
        if self._mixer is not None:
            try:
                self._mixer.stop()          # channels (Sound)
                self._mixer.music.stop()    # streaming (MP3)
            except Exception:
                pass
