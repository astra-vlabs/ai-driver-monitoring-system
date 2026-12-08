# assets/

Runtime binary assets that are **not** checked into source control.

## Required

- `shape_predictor_68_face_landmarks.dat` — dlib 68-point facial landmark model.
  Download and decompress:
  ```bash
  curl -LO http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2
  bunzip2 shape_predictor_68_face_landmarks.dat.bz2
  ```
  Place the resulting `.dat` file here. Path is configurable via
  `detection.landmark_model_path` in `config.yaml`.

- `alarm.mp3` — short alarm sound played by the Alert Module. MP3, WAV, or OGG
  all work (MP3 is streamed via `pygame.mixer.music`; WAV/OGG via
  `pygame.mixer.Sound`). Path is configurable via `alerts.alarm_sound_path`.
