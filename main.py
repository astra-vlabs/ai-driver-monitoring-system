"""Entry point — starts the in-vehicle driver monitoring loop.

Wires the camera and dlib face detector (the hardware-facing pieces) to the
hardware-independent :class:`~pipeline.MonitoringPipeline`. Designed to run as a
supervised long-running service (systemd / supervisor) that auto-restarts.

Usage:
    python main.py [--config config.yaml]
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time

from config_loader import load_config
from pipeline import MonitoringPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("driver_monitor")


def _start_webview(config, pipeline, status_provider=None) -> None:
    """Launch the embedded Flask web view in a daemon thread.

    It shares the pipeline's SQLite store, so incidents captured by the
    monitoring loop appear in the dashboard live. ``status_provider`` feeds the
    live hardware/camera connection status shown on the dashboard.
    """
    if not config.get_path("webapp.enabled", True):
        return
    from webapp import run_app

    host = config.get_path("webapp.host", "0.0.0.0")
    port = int(config.get_path("webapp.port", 8080))
    snapshot_dir = config.get_path("runtime.snapshot_dir", "incidents")

    thread = threading.Thread(
        target=run_app,
        args=(pipeline.store, snapshot_dir, host, port),
        kwargs={"status_provider": status_provider},
        name="webview",
        daemon=True,
    )
    thread.start()
    logger.info("Web view available at http://%s:%d", host, port)


def _resolve_serial_link(config, cli_port, no_serial):
    """Establish the serial link to the microcontroller BEFORE the camera.

    Order: CLI ``--serial-port`` > interactive prompt (when ``select_on_start``
    and a TTY) > config ``serial.port`` > the sole auto-detected port. Returns a
    connected ``SerialAlertLink`` or ``None`` (run without hardware alerts).
    """
    from hardware.serial_link import (
        SerialAlertLink,
        list_serial_ports,
        prompt_serial_port,
    )

    if no_serial:
        return None

    enabled = config.get_path("serial.enabled", False)
    required = bool(config.get_path("serial.required", False))
    if not enabled and cli_port is None and not required:
        logger.info("Serial hardware alerts disabled (serial.enabled=false).")
        return None

    port = cli_port or (config.get_path("serial.port", "") or None)
    if port is None:
        if config.get_path("serial.select_on_start", True) and \
                sys.stdin is not None and sys.stdin.isatty():
            port = prompt_serial_port(default=None)
        else:
            ports = list_serial_ports()
            port = ports[0]["device"] if len(ports) == 1 else None

    if port is None:
        msg = "No hardware detected. Please connect the device and try again."
        if required:
            raise SystemExit(msg)
        logger.warning("%s Running without hardware alerts.", msg)
        return None

    link = SerialAlertLink(
        port,
        baud=int(config.get_path("serial.baud", 115200)),
        alert_command=config.get_path("serial.alert_command", "ALERT"),
        min_seconds_between_alerts=float(
            config.get_path("serial.alert_cooldown_seconds", 15)
        ),
    )
    try:
        link.open()
        logger.info("Serial: CONNECTED on %s @ %d baud — microcontroller ready "
                    "for ALERT.", link.port, link.baud)
        return link
    except Exception as exc:
        if required:
            raise SystemExit(f"Could not open serial port {port}: {exc}")
        logger.warning("Serial: DISCONNECTED — could not open %s (%s). "
                       "Running without hardware alerts.", port, exc)
        return None


def _resolve_camera_source(config, cli_camera):
    """Decide which camera to use: CLI override > interactive prompt > config.

    The interactive prompt only runs when ``camera.select_on_start`` is set and
    the process has a real terminal (so it never blocks a systemd service).
    """
    from capture.selector import (
        describe_source,
        parse_camera_source,
        prompt_camera_source,
    )

    if cli_camera is not None:
        source = parse_camera_source(cli_camera)
    else:
        config_source = config.get_path("camera.source",
                                        config.get_path("camera.device_index", 0))
        select = config.get_path("camera.select_on_start", False)
        if select and sys.stdin is not None and sys.stdin.isatty():
            source = prompt_camera_source(default=parse_camera_source(config_source))
        else:
            source = parse_camera_source(config_source)

    logger.info("Using %s", describe_source(source))
    return source


def _log_diagnostics(pipeline, state_label: str) -> None:
    """Print the live feature vector so you can see WHY a state fires (throttled)."""
    f = pipeline.last_features
    if f is None:
        return
    now = time.time()
    if now - getattr(pipeline, "_last_diag_ts", 0.0) < 0.5:
        return
    pipeline._last_diag_ts = now
    logger.info(
        "[diag] %-22s ear=%.3f (thr %.3f) perclos=%.2f yawns=%d "
        "pitch=%.0f move=%.1f | %s%s",
        state_label, f.ear, pipeline.extractor.effective_ear_threshold,
        f.perclos, f.yawn_count, f.head_pitch, f.head_movement,
        "CALIBRATING " if f.calibrating else "",
        "pose:ok" if f.pose_ready else "pose:warmup",
    )


def run(config_path: str, cli_camera=None, cli_serial=None, no_serial=False,
        diagnose=False) -> None:
    import cv2  # imported here so --help works without cv2 installed

    from capture.camera import CameraStream
    from capture.selector import describe_source
    from detection.face_detector import FaceDetector

    config = load_config(config_path)

    # --- Step 1: establish the serial (COM) link to the microcontroller FIRST ---
    serial_link = _resolve_serial_link(config, cli_serial, no_serial)

    # --- Step 2: then select + verify the camera ---
    camera_source = _resolve_camera_source(config, cli_camera)
    camera = CameraStream(
        source=camera_source,
        frame_width=config.get_path("camera.frame_width", 640),
        frame_height=config.get_path("camera.frame_height", 480),
        fps=config.get_path("camera.fps", 20),
        reconnect_delay_seconds=config.get_path("camera.reconnect_delay_seconds", 2.0),
    )
    try:
        camera.open()
        if camera.read() is None:
            raise RuntimeError("camera opened but returned no frame")
    except Exception as exc:
        logger.error("Camera not reachable. Please connect the camera before "
                     "starting detection. (%s)", exc)
        if serial_link is not None:
            serial_link.close()
        raise SystemExit(1)

    pipeline = MonitoringPipeline(config, serial_link=serial_link)

    def _status():
        return {
            "serial": (serial_link.status() if serial_link is not None
                       else {"connected": False, "port": None}),
            "camera": {"source": describe_source(camera_source),
                       "connected": camera.is_open},
        }

    _start_webview(config, pipeline, status_provider=_status)

    detector = FaceDetector(
        landmark_model_path=config.get_path(
            "detection.landmark_model_path",
            "assets/shape_predictor_68_face_landmarks.dat",
        ),
        upsample=config.get_path("detection.upsample", 0),
    )
    headless = config.get_path("runtime.headless", False)
    if diagnose:
        logger.info("Diagnostics ON — watch the [diag] lines to tune thresholds. "
                    "The first few seconds are calibration; stay alert and face "
                    "the camera with eyes open.")

    logger.info("Driver monitoring started (driver=%s vehicle=%s, hardware=%s)",
                config.get_path("identity.driver_id"),
                config.get_path("identity.vehicle_id"),
                "connected" if serial_link is not None else "none")
    try:
        for frame in camera.frames():
            now = time.time()  # wall-clock: incident timestamps & screenshots use it
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            landmarks = detector.detect(gray)
            # Use the REAL frame dimensions for head-pose (an IP camera's
            # resolution is rarely the config's) — wrong size = garbage pose.
            actual_size = (frame.shape[1], frame.shape[0])

            if landmarks is None:
                result = pipeline.process_no_face(now)
                state_label = result.state.value if result else "NO_FACE"
            else:
                result = pipeline.process_landmarks(landmarks, now, actual_size, frame)
                state_label = result.state.value
                if diagnose:
                    _log_diagnostics(pipeline, state_label)

            if not headless:
                cv2.putText(frame, state_label, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                cv2.imshow("Driver Monitor", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        logger.info("Interrupted; shutting down")
    finally:
        camera.release()
        pipeline.shutdown()
        if serial_link is not None:
            serial_link.close()
        if not headless:
            cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Driver Monitoring System")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument(
        "--camera",
        default=None,
        help="Camera source: a device index (e.g. 0) or an IP stream URL "
        "(e.g. rtsp://192.168.1.10:554/stream). Skips the startup prompt.",
    )
    parser.add_argument(
        "--serial-port",
        default=None,
        help="Microcontroller COM port (e.g. COM3 or /dev/ttyUSB0). Skips the "
        "startup prompt and enables hardware ALERTs.",
    )
    parser.add_argument(
        "--no-serial",
        action="store_true",
        help="Run without the microcontroller (no hardware ALERTs).",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="Print live face measurements + classification each frame, to see "
        "why a state fires and tune thresholds.",
    )
    args = parser.parse_args()
    run(args.config, cli_camera=args.camera, cli_serial=args.serial_port,
        no_serial=args.no_serial, diagnose=args.diagnose)


if __name__ == "__main__":
    main()
