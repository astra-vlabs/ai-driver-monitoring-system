# AI-Based Driver Monitoring System

Real-time detection of driver **fatigue** and **intoxication** from an in-cab camera. When it detects
either condition, the system raises in-vehicle alerts, can trigger a GSM call/SMS through an
ESP32 + SIM800L alert box, saves a time-stamped screenshot, and reports the incident to a fleet-manager
backend.

```
Camera → face detection (dlib, 68 landmarks) → feature extraction (EAR / MAR / PERCLOS / head pose)
       → inference (rule engine or ML model) → { local alarm + TTS | serial ALERT → SIM800L | backend notification }
```

Only feature vectors and incident snapshots leave the device. Raw video is never transmitted.

## Key features

- **Camera sources**: local webcam (by index), RTSP, or MJPEG/HTTP, including ESP32-CAM streams such as
  `http://<ip>:81/stream`. An interactive picker runs at start-up, or set the source with
  `--camera` / `config.yaml`.
- **Swappable classifier**: `inference/rule_engine.py` (default) and `inference/ml_model.py` share a
  `classify(features) -> Classification` interface.
- **Incident capture**: screenshots annotated with event type and timestamp, stored under
  `incidents/<YYYY-MM-DD>/` and recorded in a local SQLite store. "No face detected" is shown but never
  sounds the alarm.
- **Embedded web view** (Flask, port 8080) with incidents by day and time, plus a JSON API.
- **Hardware alert box**: on detection the edge app writes `ALERT` over serial. The ESP32 firmware
  then sounds a buzzer, places a call and sends an SMS through a SIM800L.
- **Fleet backend** (FastAPI + SQLAlchemy) with JWT auth, drivers, vehicles, incidents and a Jinja2
  dashboard.
- **Flutter mobile app** that mirrors the embedded web view.
- **Notifications** to the backend REST API, SMS (Africa's Talking) and e-mail (SMTP), configured in
  `config.yaml`.

## Technology stack

- **Edge**: Python 3, OpenCV, dlib, imutils, NumPy/SciPy, scikit-learn, pygame + pyttsx3 (alarm/TTS),
  pyserial, gpsd-py3, Flask
- **Backend**: FastAPI, SQLAlchemy (SQLite by default, PostgreSQL via `psycopg2`), python-jose,
  passlib[bcrypt], Jinja2
- **Firmware**: ESP32 (Arduino core) + SIM800L
- **Mobile**: Flutter
- **Tests**: pytest (runs without camera/dlib/OpenCV)

## Project structure

```
ai-driver-monitoring-system/
├── main.py              Edge entry point (serial link → camera → monitoring loop + embedded web view)
├── pipeline.py          Hardware-independent per-frame orchestration
├── serve_web.py         Stand-alone web view/API server (no camera)
├── config.yaml          All thresholds and settings; secrets via ${ENV} expansion
├── config_loader.py     YAML + ${VAR:-default} loader (.env supported)
├── capture/             Camera abstraction + interactive source selector
├── detection/           Face detector + feature extractor
├── inference/           Rule engine, ML model wrapper, driver-state definitions
├── alerts/              Alarm/TTS + employer notifications (REST/SMS/e-mail)
├── hardware/            Serial link to the alert box
├── gps/                 GPS reader + NMEA parsing
├── storage/             SQLite incident store + screenshot writer
├── webapp/              Embedded Flask web view + JSON API
├── backend/             FastAPI fleet server (routers: auth, drivers, vehicles, incidents, dashboard)
├── dashboard/templates/ Fleet dashboard template
├── mobile/              Flutter app
├── firmware/SIM800L_Emergency_Alert_System/   ESP32 + SIM800L alert-box sketch
├── tests/               pytest suite
├── deploy/              systemd unit (driver-monitor.service)
├── assets/              dlib landmark model + alarm sound (see assets/README.md)
├── docs/                How-The-System-Works.pdf (+ generator script), methodology chapter
├── release/             prebuilt Android APK
└── system.md            Full design specification (referenced throughout the code)
```

## Installation

```bash
python -m pip install -r requirements.txt     # full edge + backend dependencies (includes dlib/OpenCV)
cp .env.example .env                          # fill in identity, backend URL and secrets
```

Required runtime assets (see `assets/README.md`):

- `assets/shape_predictor_68_face_landmarks.dat`, the dlib 68-point model (download from
  <http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2> and decompress it)
- `assets/alarm.mp3`, the alarm sound (MP3/WAV/OGG)

## Configuration

`config.yaml` sections: `camera`, `detection`, `thresholds` (EAR/MAR/PERCLOS/head pose), `alerts`,
`notifications` (backend URL, SMS, e-mail), `gps`, `identity` (driver/vehicle IDs), `serial`,
`runtime`, `webapp`. Values such as `${DEVICE_API_KEY:-}` are expanded from the environment or `.env`.

Key `.env` variables: `DRIVER_ID`, `VEHICLE_ID`, `BACKEND_URL`, `DEVICE_API_KEY`, `AT_USERNAME` /
`AT_API_KEY` / `AT_SENDER_ID` (Africa's Talking), `SMTP_*`, `DATABASE_URL`, `JWT_SECRET`,
`JWT_EXPIRE_MINUTES`.

## Running

### Edge monitoring loop

The serial link to the alert box is opened **before** the camera.

```bash
python main.py                                  # prompts for COM port, then camera
python main.py --serial-port COM4               # skip the COM prompt
python main.py --no-serial                      # run without the alert box
python main.py --camera 0                       # webcam by index
python main.py --camera rtsp://user:pass@192.168.1.10:554/stream
python main.py --camera 192.168.43.100:81/stream   # scheme-less URL with a path → treated as HTTP/MJPEG
```

`main.py` also starts the embedded web view at `http://<host>:8080`. Its routes are `/`, `/day/<day>`,
`/incident/<id>`, `/screenshots/<path>`, `/api/summary`, `/api/days`, `/api/incidents`,
`/api/incident/<id>`, `/api/status` (hardware/camera connection state) and `/healthz`.

Typical ESP32-CAM workflow: connect the camera and computer to the same hotspot, open
`http://<cam-ip>:81/stream` once to confirm the picture, then **close that tab** (the camera serves one
client at a time). Run `python main.py`, press `i` at the camera prompt and paste the address.

### Web view only (no camera)

```bash
python serve_web.py --config config.yaml       # binds 0.0.0.0:8080 by default (--host/--port to override)
```

The API sends `Access-Control-Allow-Origin: *`. If a phone cannot connect, check that the server is
bound to `0.0.0.0`, that you used the machine's LAN IP, and that the firewall allows inbound TCP 8080.

### Fleet backend

```bash
uvicorn backend.main:app --reload               # http://localhost:8000 (dashboard at /)
```

A default manager account is created from `ADMIN_USERNAME` / `ADMIN_PASSWORD`, falling back to
`admin` / `admin123`. **Set these and `JWT_SECRET` before deploying.**

### Alert-box firmware

Open `firmware/SIM800L_Emergency_Alert_System/SIM800L_Emergency_Alert_System.ino` in the Arduino IDE
(ESP32 board). The SIM800L connects on UART2 (RX 16, TX 17) and the buzzer on GPIO 25. Set
`phoneNumber[]` to the recipient's number before flashing. The sketch listens on USB serial at
**115200 baud** for the line `ALERT`, so you can test it from the Serial Monitor. Sending `ALERT` places a
real call and SMS.

Serial behaviour on the Python side is configured under `serial:` in `config.yaml` (`enabled`, `port`,
`baud`, `select_on_start`, `required`, `alert_command`, `alert_cooldown_seconds`).

### Mobile app

```bash
cd mobile
flutter pub get
flutter run
```

In **Settings** set the base URL of the device running the web view: `http://10.0.2.2:8080` from the
Android emulator, or `http://<lan-ip>:8080` from a phone. The app shows overview stats, incidents by
day, and incident detail with the screenshot, confidence, driver, vehicle and GPS. It uses `/api/summary`,
`/api/days`, `/api/incidents`, `/api/incident/<id>`, `/screenshots/<path>` and `/healthz`. Cleartext
HTTP is enabled for LAN use. A prebuilt APK is in `release/`.

### Supervised deployment (Linux)

`deploy/driver-monitor.service` runs `/opt/driver_monitor/.venv/bin/python main.py --config config.yaml`
under systemd. Headless runs never block on prompts; they use the values in `config.yaml`.

## Tests

The suite needs only lightweight dependencies:

```bash
python -m pip install numpy pyyaml python-dotenv pytest fastapi uvicorn sqlalchemy \
    "python-jose[cryptography]" "passlib[bcrypt]" python-multipart jinja2 httpx pydantic requests
python -m pytest
```

## Documentation

- `docs/How-The-System-Works.pdf`: plain-language guide (regenerate with `python docs/make_guide_pdf.py`)
- `docs/chapter-3-methodology.docx`: project report chapter
- `system.md`: design specification (section numbers are referenced in code comments)
- `DESIGN.md`: design-token reference used by the web view, mobile theme and PDF guide
