"""Embedded Flask web view for the Driver Monitoring System.

Reads the local SQLite incident store and serves the timestamp-stamped
screenshots, organised by day and time. Started in-process by ``main.py`` so a
single ``python main.py --config config.yaml`` runs both the monitoring loop and
this dashboard.

``create_app(store, screenshot_dir)`` is a standard Flask application factory so
the app is equally usable under a WSGI server or Flask's test client.
"""

from __future__ import annotations

import os
from typing import Optional

from flask import Flask, abort, render_template, send_from_directory

from storage.incident_store import IncidentStore

# Human-friendly labels + Airbnb-palette accents for each event type.
EVENT_META = {
    "FATIGUE_ALERT": {"label": "Fatigue", "tone": "warn"},
    "INTOXICATION_SUSPECTED": {"label": "Intoxication", "tone": "danger"},
    "DROWSY_WARNING": {"label": "Drowsy", "tone": "soft"},
    "DRIVER_ABSENT": {"label": "No face", "tone": "muted"},
}


def incident_json(incident: dict) -> dict:
    """Enrich a stored incident row for API consumers (e.g. the mobile app).

    Adds the same human label + tone the web view shows, and a relative
    ``screenshot_url`` the client prepends its base URL to.
    """
    meta = EVENT_META.get(incident["event_type"], {})
    rel = incident.get("screenshot_path")
    return {
        **incident,
        "event_label": meta.get("label", incident["event_type"]),
        "event_tone": meta.get("tone", "muted"),
        "screenshot_url": f"/screenshots/{rel}" if rel else None,
    }


def create_app(store: IncidentStore, screenshot_dir: str,
               status_provider=None) -> Flask:
    app = Flask(__name__)
    app.config["STORE"] = store
    app.config["SCREENSHOT_DIR"] = os.path.abspath(screenshot_dir)
    # Callable returning live hardware/camera connection status (or None).
    app.config["STATUS_PROVIDER"] = status_provider

    @app.after_request
    def add_cors_headers(resp):
        # Allow the Flutter **web** build (and any browser client) to read the
        # API/screenshots cross-origin. Native mobile builds ignore CORS, but
        # this is required for the Chrome build and is otherwise harmless.
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return resp

    @app.template_filter("event_label")
    def event_label(value: str) -> str:
        return EVENT_META.get(value, {}).get("label", value)

    @app.template_filter("event_tone")
    def event_tone(value: str) -> str:
        return EVENT_META.get(value, {}).get("tone", "muted")

    @app.template_filter("pct")
    def pct(value) -> str:
        try:
            return f"{float(value) * 100:.0f}%"
        except (TypeError, ValueError):
            return "—"

    @app.route("/")
    def index():
        summary = store.summary()
        days = store.days()
        recent = store.list_incidents(limit=8)
        provider = app.config.get("STATUS_PROVIDER")
        return render_template(
            "index.html", summary=summary, days=days, recent=recent,
            status=(provider() if provider else None),
        )

    @app.route("/day/<day>")
    def day_view(day: str):
        incidents = store.list_incidents(day=day, limit=1000)
        if not incidents:
            # Distinguish an empty-but-valid day request from a typo'd date.
            if day not in {d["day"] for d in store.days()}:
                abort(404)
        return render_template("day.html", day=day, incidents=incidents)

    @app.route("/incident/<int:incident_id>")
    def incident_view(incident_id: int):
        incident = store.get(incident_id)
        if incident is None:
            abort(404)
        return render_template("incident.html", i=incident)

    @app.route("/screenshots/<path:relpath>")
    def screenshot(relpath: str):
        """Serve a stored screenshot image (day-organised relative path)."""
        return send_from_directory(app.config["SCREENSHOT_DIR"], relpath)

    # ---- JSON API (consumed by the Flutter mobile app) ----
    @app.route("/api/incidents")
    def api_incidents():
        from flask import jsonify, request

        rows = store.list_incidents(
            day=request.args.get("day"),
            event_type=request.args.get("event_type"),
            limit=int(request.args.get("limit", 500)),
        )
        return jsonify([incident_json(r) for r in rows])

    @app.route("/api/incident/<int:incident_id>")
    def api_incident(incident_id: int):
        from flask import jsonify

        incident = store.get(incident_id)
        if incident is None:
            abort(404)
        return jsonify(incident_json(incident))

    @app.route("/api/summary")
    def api_summary():
        from flask import jsonify

        return jsonify(store.summary())

    @app.route("/api/days")
    def api_days():
        from flask import jsonify

        return jsonify(store.days())

    @app.route("/api/status")
    def api_status():
        """Live hardware (serial) + camera connection status."""
        from flask import jsonify

        provider = app.config.get("STATUS_PROVIDER")
        return jsonify(provider() if provider else {})

    @app.route("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


def run_app(store: IncidentStore, screenshot_dir: str,
            host: str = "0.0.0.0", port: int = 8080,
            status_provider=None) -> None:
    """Blocking run helper (used when launching the web view in a thread)."""
    app = create_app(store, screenshot_dir, status_provider=status_provider)
    # Flask's built-in server is fine for this local, low-traffic view.
    app.run(host=host, port=port, use_reloader=False, threaded=True)
