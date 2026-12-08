"""Employer/fleet-manager notification module.

Delivers incident reports to the backend (primary) with SMS and email fallbacks.
The payload builder is a pure function so it can be unit-tested without network
access; delivery methods are best-effort and log rather than raise.
"""

from __future__ import annotations

import logging
import smtplib
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def build_incident_payload(
    *,
    driver_id: str,
    vehicle_id: str,
    event_type: str,
    timestamp: str,
    confidence_score: float,
    gps_location: Optional[Dict[str, float]] = None,
    snapshot_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble the incident JSON exactly as the backend expects it.

    Matches the schema in system.md §4.6. ``timestamp`` should be an ISO-8601
    UTC string (e.g. ``2025-09-15T22:34:11Z``).
    """
    return {
        "driver_id": driver_id,
        "vehicle_id": vehicle_id,
        "event_type": event_type,
        "timestamp": timestamp,
        "gps_location": gps_location,
        "confidence_score": round(float(confidence_score), 4),
        "snapshot_url": snapshot_url,
    }


class NotificationManager:
    """Sends incident notifications over REST / SMS / email."""

    def __init__(self, config):
        n = config.get_path("notifications", {})
        self.backend_url = n.get("backend_url", "")
        self.api_key = n.get("api_key", "")
        self.timeout = float(n.get("request_timeout_seconds", 5.0))
        self.sms_enabled = bool(n.get("sms_enabled", False))
        self.email_enabled = bool(n.get("email_enabled", False))
        self._sms_cfg = n.get("sms", {}) or {}
        self._email_cfg = n.get("email", {}) or {}

    # --- primary: REST POST to backend ---
    def send_to_backend(self, payload: Dict[str, Any]) -> bool:
        if not self.backend_url:
            logger.warning("No backend_url configured; skipping REST notification")
            return False
        try:
            import requests

            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["X-API-Key"] = self.api_key
            resp = requests.post(
                self.backend_url, json=payload, headers=headers, timeout=self.timeout
            )
            resp.raise_for_status()
            logger.info("Incident posted to backend (%s)", resp.status_code)
            return True
        except Exception as exc:
            logger.error("Backend notification failed: %s", exc)
            return False

    # --- fallback: SMS ---
    def send_sms(self, message: str, recipients: Optional[List[str]] = None) -> bool:
        if not self.sms_enabled:
            return False
        recipients = recipients or self._sms_cfg.get("recipients", [])
        if not recipients:
            logger.warning("SMS enabled but no recipients configured")
            return False
        provider = self._sms_cfg.get("provider", "africastalking")
        try:
            if provider == "africastalking":
                return self._send_sms_africastalking(message, recipients)
            if provider == "twilio":
                return self._send_sms_twilio(message, recipients)
            logger.error("Unknown SMS provider: %s", provider)
            return False
        except Exception as exc:
            logger.error("SMS send failed: %s", exc)
            return False

    def _send_sms_africastalking(self, message: str, recipients: List[str]) -> bool:
        import africastalking

        africastalking.initialize(
            self._sms_cfg.get("username", ""), self._sms_cfg.get("api_key", "")
        )
        sms = africastalking.SMS
        sender = self._sms_cfg.get("sender_id") or None
        sms.send(message, recipients, sender_id=sender)
        logger.info("SMS dispatched to %d recipient(s)", len(recipients))
        return True

    def _send_sms_twilio(self, message: str, recipients: List[str]) -> bool:  # pragma: no cover
        from twilio.rest import Client

        client = Client(self._sms_cfg.get("username"), self._sms_cfg.get("api_key"))
        for to in recipients:
            client.messages.create(
                body=message, from_=self._sms_cfg.get("sender_id"), to=to
            )
        return True

    # --- secondary: email ---
    def send_email(self, subject: str, body: str,
                   recipients: Optional[List[str]] = None) -> bool:
        if not self.email_enabled:
            return False
        recipients = recipients or self._email_cfg.get("recipients", [])
        if not recipients:
            logger.warning("Email enabled but no recipients configured")
            return False
        try:
            msg = MIMEText(body)
            msg["Subject"] = subject
            msg["From"] = self._email_cfg.get("from_addr", "")
            msg["To"] = ", ".join(recipients)

            host = self._email_cfg.get("smtp_host", "")
            port = int(self._email_cfg.get("smtp_port", 587))
            with smtplib.SMTP(host, port, timeout=self.timeout) as server:
                server.starttls()
                user = self._email_cfg.get("username")
                if user:
                    server.login(user, self._email_cfg.get("password", ""))
                server.sendmail(msg["From"], recipients, msg.as_string())
            logger.info("Incident email sent to %d recipient(s)", len(recipients))
            return True
        except Exception as exc:
            logger.error("Email send failed: %s", exc)
            return False

    def notify_incident(self, payload: Dict[str, Any]) -> Dict[str, bool]:
        """Deliver an incident across all configured channels.

        Returns a per-channel success map. The backend is primary; SMS/email are
        best-effort fallbacks that also fire so a manager is reached even if the
        backend is unreachable.
        """
        summary = (
            f"[{payload['event_type']}] driver {payload['driver_id']} / "
            f"vehicle {payload['vehicle_id']} at {payload['timestamp']} "
            f"(confidence {payload['confidence_score']})"
        )
        results = {"backend": self.send_to_backend(payload)}
        if self.sms_enabled:
            results["sms"] = self.send_sms(summary)
        if self.email_enabled:
            results["email"] = self.send_email("Driver incident alert", summary)
        return results
