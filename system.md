# AI-Based Driver Monitoring System — System Blueprint

**Project Title:** Real-Time Driver Fatigue and Intoxication Detection System  
**Language/Platform:** Python  
**Document Type:** System Architecture & Feature Blueprint  
**Version:** 1.0  

---

## 1. System Overview

This document defines the architecture, features, modules, and data flow for an AI-based driver monitoring system. The system uses computer vision and machine learning to detect driver fatigue and intoxication in real time, trigger alerts, and notify fleet managers via a backend dashboard.

The system is designed to run on a mobile device or embedded system (e.g., Raspberry Pi) mounted inside a vehicle, with a connected camera pointing at the driver's face.

---

## 2. Core Objectives

| # | Objective | Description |
|---|-----------|-------------|
| 1 | Fatigue Detection | Detect driver fatigue via eye closure (PERCLOS), yawning frequency, and head drop/tilt using computer vision |
| 2 | Intoxication Detection | Detect signs of intoxication via erratic head movement, slow eye response, and unusual facial micro-expressions |
| 3 | Real-Time Driver Alerts | Trigger audible alarms and voice notifications inside the vehicle when fatigue is detected |
| 4 | Employer Notification | Send push/SMS/email alerts to fleet managers when intoxication is detected, including timestamp and GPS location |
| 5 | Fleet Dashboard | Provide a web-based dashboard for managers to view driver status, incident history, and reports |

---

## 3. High-Level System Architecture

```
[ Camera (USB/Pi Camera) ]
        |
        v
[ Frame Capture Module ]      <-- Continuously reads video frames
        |
        v
[ Face Detection Engine ]     <-- Locates face and facial landmarks in frame
        |
        v
[ Feature Extraction Layer ]  <-- Extracts: EAR, MAR, head pose angles, blink rate
        |
        v
[ AI Inference Engine ]       <-- Classifies: Normal / Fatigued / Possibly Intoxicated
        |
       / \
      /   \
     v     v
[ Alert Module ]        [ Notification Module ]
  - Buzzer/Sound          - REST API call to backend
  - Voice TTS             - SMS / Push alert to employer
        |
        v
[ Backend Server ]            <-- Logs events, stores history, serves dashboard
        |
        v
[ Fleet Manager Dashboard ]   <-- Web UI for real-time monitoring and reports
```

---

## 4. Module Breakdown

### 4.1 Frame Capture Module

**Purpose:** Continuously reads video frames from the camera and passes them to the face detection engine.

**Key Behaviours:**
- Opens video stream from camera device (USB or CSI camera)
- Reads frames at a target framerate (e.g., 15–30 FPS)
- Handles camera disconnection gracefully with error recovery
- Optionally saves frames to disk for logging during incidents

**Key Python Libraries:**
- `opencv-python` (cv2) — frame capture and image processing
- `imutils` — frame resizing and convenience utilities

---

### 4.2 Face Detection Engine

**Purpose:** Detects the driver's face within each frame and identifies 68 facial landmarks.

**Key Behaviours:**
- Detects presence of face in frame (raises "driver absent" alert if no face detected for N seconds)
- Extracts landmark coordinates for eyes, mouth, nose, and jaw
- Handles varying lighting conditions and partial occlusions where possible

**Facial Landmark Regions Used:**
- Left eye: landmarks 36–41
- Right eye: landmarks 42–47
- Mouth/jaw: landmarks 48–68
- Nose bridge and chin: for head pose estimation

**Key Python Libraries:**
- `dlib` — 68-point facial landmark predictor
- `opencv-python` — face region cropping and display
- `face_recognition` — optional face identity verification

---

### 4.3 Feature Extraction Layer

**Purpose:** Computes numerical features from facial landmarks that serve as inputs to the AI model.

#### 4.3.1 Eye Aspect Ratio (EAR)
- Measures how open the eye is using vertical and horizontal landmark distances
- A sustained low EAR (e.g., below 0.25 for more than 2 seconds) indicates eye closure / drowsiness
- Formula: `EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)`

#### 4.3.2 PERCLOS (Percentage of Eye Closure)
- Tracks the percentage of time the eye is 80%+ closed over a rolling time window (e.g., 60 seconds)
- PERCLOS > 15% is a clinically validated fatigue indicator

#### 4.3.3 Mouth Aspect Ratio (MAR)
- Measures mouth openness to detect yawning
- A high MAR (e.g., above 0.6) sustained for 2+ seconds indicates a yawn event
- Consecutive yawns within a time window raise the fatigue score

#### 4.3.4 Head Pose Estimation
- Estimates pitch (nodding), yaw (turning), and roll (tilting) angles from 3D-to-2D projection of landmarks
- Head drop (high pitch angle) is a key fatigue indicator
- Erratic or slow head movements are flagged as potential intoxication indicators

#### 4.3.5 Blink Rate
- Normal blink rate: 15–20 blinks per minute
- Abnormally low blink rate may indicate fatigue or fixation
- Abnormally slow blink (long closure per blink) also contributes to fatigue score

**Key Python Libraries:**
- `numpy` — vector math for EAR, MAR, pose calculations
- `scipy.spatial` — Euclidean distance computation
- `imutils` — facial rectangle and landmark utilities

---

### 4.4 AI Inference Engine

**Purpose:** Takes extracted features and classifies the driver's state.

#### 4.4.1 Classification States

| State | Description | Trigger Condition |
|-------|-------------|-------------------|
| `NORMAL` | Driver is alert and safe | EAR normal, MAR normal, head stable |
| `DROWSY_WARNING` | Early signs of fatigue detected | EAR slightly low, 1–2 yawns, mild head nod |
| `FATIGUE_ALERT` | Significant fatigue confirmed | PERCLOS > 15%, repeated yawns, head drops |
| `INTOXICATION_SUSPECTED` | Behavioural patterns suggest intoxication | Erratic head movement, slow eye response, unusual patterns |

#### 4.4.2 Model Options (Choose One)

**Option A — Rule-Based Threshold Engine (Baseline)**
- Uses hardcoded thresholds for EAR, MAR, PERCLOS, and head angles
- Fast, interpretable, no training data required
- Suitable for initial deployment and testing

**Option B — Machine Learning Classifier**
- Input: feature vector `[EAR, MAR, PERCLOS, blink_rate, head_pitch, head_yaw, head_roll]`
- Model: Random Forest or SVM trained on labelled driver behaviour datasets
- Output: probability scores per class
- Libraries: `scikit-learn`, `joblib` (for model serialisation)

**Option C — Deep Learning Model (Advanced)**
- CNN or LSTM-based model operating directly on sequences of facial feature vectors
- Better temporal pattern recognition for fatigue progression
- Libraries: `TensorFlow` / `PyTorch`, `Keras`

**Recommended starting point:** Option A (rule-based) for MVP, then migrate to Option B.

---

### 4.5 Alert Module

**Purpose:** Notifies the driver in real time when fatigue is detected.

#### Alert Levels:

| Level | Trigger | Alert Type |
|-------|---------|------------|
| Level 1 — Warning | `DROWSY_WARNING` state | Short beep sound |
| Level 2 — Alert | `FATIGUE_ALERT` state | Continuous alarm + TTS voice message |
| Level 3 — Critical | Prolonged fatigue or head drop | Loud alarm + repeated voice prompt + haptic (if supported) |

**Voice Messages (TTS):**
- "Warning: You appear to be drowsy. Please stay alert."
- "Alert: Fatigue detected. Please pull over and rest."
- "Critical: Danger detected. Stop driving immediately."

**Key Python Libraries:**
- `pygame` — play audio alarm files (.wav/.mp3)
- `pyttsx3` — offline text-to-speech (TTS) engine (no internet required)
- `playsound` — lightweight audio playback alternative

---

### 4.6 Notification Module

**Purpose:** Notifies the employer/fleet manager when intoxication is suspected or a critical event occurs.

**Notification Triggers:**
- `INTOXICATION_SUSPECTED` state persists for more than N seconds
- Driver is unresponsive to fatigue alerts for extended period
- Camera disconnected or face not detected for extended period (possible tampering)

**Notification Payload (JSON):**
```json
{
  "driver_id": "DRV-0042",
  "vehicle_id": "ZW-4521-H",
  "event_type": "INTOXICATION_SUSPECTED",
  "timestamp": "2025-09-15T22:34:11Z",
  "gps_location": { "lat": -17.8292, "lng": 31.0522 },
  "confidence_score": 0.87,
  "snapshot_url": "https://server/incidents/snapshot_042.jpg"
}
```

**Delivery Channels:**
- REST API POST to backend server (primary)
- SMS via Africa's Talking API or Twilio (fallback)
- Email via SMTP (secondary notification)

**Key Python Libraries:**
- `requests` — HTTP POST to backend API
- `africastalking` — SMS notifications (Zimbabwe-relevant)
- `smtplib` / `email` — email notifications

---

### 4.7 GPS Integration Module

**Purpose:** Attaches location data to incident notifications.

**Key Behaviours:**
- Reads GPS coordinates from a USB GPS module (e.g., NEO-6M) or from device's location API
- Polls location every N seconds and caches the last known coordinate
- Attaches location to every incident payload

**Key Python Libraries:**
- `gpsd-py3` or `serial` — read from USB GPS hardware
- `geopy` — reverse geocoding (optional: convert coordinates to street address)

---

### 4.8 Backend Server

**Purpose:** Receives incident data from vehicles, stores logs, and serves the fleet dashboard.

**Technology Stack:**
- Framework: `FastAPI` (Python) — high-performance REST API
- Database: `PostgreSQL` — stores drivers, vehicles, incidents, alerts
- ORM: `SQLAlchemy` — database interaction layer
- Authentication: `JWT` tokens for fleet manager login
- File Storage: local disk or S3-compatible store for incident snapshots

**Key API Endpoints:**

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/incidents/` | Receive new incident report from vehicle |
| GET | `/api/incidents/` | List all incidents (with filters) |
| GET | `/api/incidents/{id}` | Get single incident details |
| GET | `/api/drivers/` | List all registered drivers |
| GET | `/api/vehicles/` | List all registered vehicles |
| GET | `/api/dashboard/summary` | Summary stats for dashboard |
| POST | `/api/auth/login` | Fleet manager authentication |

---

### 4.9 Fleet Manager Dashboard

**Purpose:** Web interface for fleet managers to monitor drivers, view alerts, and analyse reports.

**Key Features:**
- Live status view: map of all active vehicles with driver state colour codes (green/yellow/red)
- Incident feed: real-time list of fatigue and intoxication alerts
- Driver profiles: history per driver — incident count, patterns, trends
- Reports: exportable CSV/PDF reports by date range, driver, or vehicle
- Notification settings: configure SMS/email recipients per fleet

**Technology Options:**
- Simple: `Jinja2` templates served by FastAPI (no frontend framework needed)
- Advanced: Separate React/Vue frontend consuming the FastAPI backend

---

## 5. Data Flow Summary

```
1. Camera captures frame
2. Frame → Face Detection → Landmarks extracted
3. Landmarks → Feature Extraction → [EAR, MAR, PERCLOS, Head Pose, Blink Rate]
4. Features → AI Engine → State classified
5a. If DROWSY/FATIGUE → Alert Module → Sound + TTS in vehicle
5b. If INTOXICATION_SUSPECTED → Notification Module → POST to Backend + SMS to Manager
6. Backend stores event → Dashboard updates → Manager receives alert
```

---

## 6. Key Configuration Parameters

All thresholds and settings should be stored in a `config.yaml` or `.env` file, not hardcoded.

```yaml
camera:
  device_index: 0
  fps: 20
  frame_width: 640
  frame_height: 480

thresholds:
  ear_threshold: 0.25          # Below this = eye closed
  ear_consec_frames: 48        # Frames of closure before alert
  mar_threshold: 0.60          # Above this = yawning
  yawn_consec_frames: 20       # Frames of yawning before counting
  perclos_window_seconds: 60   # Rolling window for PERCLOS
  perclos_threshold: 0.15      # 15% closure = fatigue
  head_pitch_threshold: 25     # Degrees forward head drop
  intox_erratic_threshold: 15  # Erratic head movement score

alerts:
  alarm_sound_path: "assets/alarm.wav"
  voice_enabled: true
  voice_rate: 150

notifications:
  backend_url: "https://api.astraminds.co.zw/api/incidents/"
  sms_enabled: true
  email_enabled: true

gps:
  enabled: true
  port: "/dev/ttyUSB0"
  baud_rate: 9600
```

---

## 7. Directory Structure (Python Project)

```
driver_monitor/
│
├── main.py                    # Entry point — starts the monitoring loop
├── config.yaml                # All configurable parameters
├── requirements.txt           # Python dependencies
│
├── capture/
│   └── camera.py              # Frame capture module
│
├── detection/
│   ├── face_detector.py       # Face and landmark detection
│   └── feature_extractor.py   # EAR, MAR, PERCLOS, head pose
│
├── inference/
│   ├── rule_engine.py         # Threshold-based state classifier
│   └── ml_model.py            # ML/DL model wrapper (if used)
│
├── alerts/
│   ├── alarm.py               # Sound and TTS alerts
│   └── notification.py        # REST API, SMS, and email sender
│
├── gps/
│   └── gps_reader.py          # GPS coordinate polling
│
├── backend/
│   ├── main.py                # FastAPI app entry point
│   ├── models.py              # SQLAlchemy database models
│   ├── schemas.py             # Pydantic request/response schemas
│   ├── routers/
│   │   ├── incidents.py       # Incident endpoints
│   │   ├── drivers.py         # Driver management endpoints
│   │   └── auth.py            # Authentication endpoints
│   └── database.py            # Database connection setup
│
├── dashboard/
│   └── templates/             # Jinja2 HTML templates for web dashboard
│
├── assets/
│   ├── alarm.wav              # Alert sound file
│   └── shape_predictor_68.dat # dlib facial landmark model file
│
├── models/
│   └── fatigue_model.pkl      # Trained ML model (if applicable)
│
└── tests/
    ├── test_feature_extractor.py
    ├── test_rule_engine.py
    └── test_notifications.py
```

---

## 8. Python Dependencies Summary

```
# requirements.txt

# Computer Vision & Face Detection
opencv-python>=4.8.0
dlib>=19.24.0
imutils>=0.5.4
face_recognition>=1.3.0

# Numerical & Scientific
numpy>=1.24.0
scipy>=1.11.0

# Machine Learning (if Option B used)
scikit-learn>=1.3.0
joblib>=1.3.0

# Deep Learning (if Option C used)
tensorflow>=2.13.0
# OR
torch>=2.0.0

# Alerts & Audio
pygame>=2.5.0
pyttsx3>=2.90

# Notifications & Networking
requests>=2.31.0
africastalking>=1.2.7
smtplib  # built-in

# GPS
gpsd-py3>=0.3.0
pyserial>=3.5

# Backend
fastapi>=0.103.0
uvicorn>=0.23.0
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.0
python-jose>=3.3.0   # JWT
passlib>=1.7.4       # Password hashing
python-multipart>=0.0.6

# Configuration
pyyaml>=6.0
python-dotenv>=1.0.0

# Testing
pytest>=7.4.0
```

---

## 9. Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| Latency | Detection-to-alert time ≤ 500ms |
| Frame Processing Rate | ≥ 15 FPS on embedded hardware |
| Uptime | System must restart automatically on crash (use `systemd` or `supervisor`) |
| Offline Operation | Core detection and in-vehicle alerts must work without internet |
| Internet Dependency | Only notifications to backend require connectivity |
| Privacy | No raw video is transmitted; only feature vectors and snapshots on incidents |
| Power | Should survive brief power interruptions via UPS or capacitor buffer |

---

## 10. Deployment Targets

| Target | Hardware | Notes |
|--------|----------|-------|
| Development / Testing | PC with USB webcam | Full feature support |
| Embedded In-Vehicle | Raspberry Pi 4 (4GB RAM) + Pi Camera | Lightweight model preferred |
| Mobile Device | Android phone with Python via Kivy/BeeWare | Camera API integration required |
| Cloud Backend | VPS or cloud server (Ubuntu 22.04) | FastAPI + PostgreSQL + Nginx |

---

## 11. Future Enhancements (Out of Scope for MVP)

- Breath alcohol sensor (MQ-3) integration for hardware-level intoxication confirmation
- Driver identity verification via face recognition at session start
- Integration with vehicle OBD-II port for speed and brake pattern correlation
- National traffic authority API integration for licence verification
- Mobile app for drivers to view their own performance scores
- Offline ML model updates via OTA (over-the-air) update mechanism

---

*Blueprint prepared for: AI-Based Driver Monitoring System*  
*Prepared by: AstraMinds Development Team*  
*Last Updated: July 2026*
