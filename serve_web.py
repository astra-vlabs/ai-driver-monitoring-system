"""Standalone launcher for the Flask web view + mobile JSON API.

Runs ONLY the dashboard/API against the local incident store — no camera, no
monitoring loop — so it stays up independently and is reliable for viewing
incidents or developing the mobile app.

    python serve_web.py --config config.yaml
    python serve_web.py --port 8080 --host 0.0.0.0

Use this instead of `python main.py` when you just want the dashboard/API up
(e.g. testing the mobile/web app) without a camera attached.
"""

from __future__ import annotations

import argparse
import logging
import socket

from config_loader import load_config
from storage.incident_store import IncidentStore
from webapp import create_app

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _lan_ip() -> str:
    """Best-effort primary LAN IP (the address phones on the Wi-Fi should use)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # no packets sent; just picks the route
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="Driver Monitor — standalone web view/API")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--host", default=None, help="Bind host (default from config, else 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (default from config, else 8080)")
    args = parser.parse_args()

    config = load_config(args.config)
    host = args.host or config.get_path("webapp.host", "0.0.0.0")
    port = args.port or int(config.get_path("webapp.port", 8080))
    db = config.get_path("runtime.incident_db", "incidents.db")
    shots = config.get_path("runtime.snapshot_dir", "incidents")

    store = IncidentStore(db)
    app = create_app(store, shots)

    ip = _lan_ip()
    print("\n  Driver Monitor dashboard + API is starting.")
    print(f"  reading incidents from: {db}")
    print("  reachable at:")
    print(f"    on this PC : http://127.0.0.1:{port}/")
    print(f"    on the LAN : http://{ip}:{port}/   <- enter this in the mobile app")
    if host not in ("0.0.0.0", ip):
        print(f"  NOTE: bound to {host}; set webapp.host: 0.0.0.0 for LAN access.")
    print("  (Windows may prompt to allow Python through the firewall — click Allow.)\n")

    # Foreground/blocking — stays up until Ctrl-C, unlike the daemon thread in main.py.
    app.run(host=host, port=port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
