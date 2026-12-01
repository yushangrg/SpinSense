# SpinSense

Low-cost predictive maintenance for washing machines, using vibration sensing and anomaly detection.

SpinSense analyses 3-axis vibration recorded during the spin cycle. It is first **calibrated** on a
recording of the machine running normally, then **monitors** other recordings one second at a time.
Each second is checked by two detectors: an **Isolation Forest** model and an **RMS threshold**
suitable for the ESP32. Results appear on a live web dashboard.

## Project structure

```
SpinSense/
├── app.py                    Flask web server and API
├── config.py                 Project settings
├── requirements.txt
├── spinsense/
│   ├── recording.py          CSV loading and playback (phyphox phone app / ESP32)
│   ├── features.py           Feature extraction (RMS, peak, FFT)
│   ├── detector.py           Isolation Forest + RMS threshold
│   └── monitor.py            Calibration, monitoring and history
├── templates/index.html      Dashboard page
├── static/css/style.css      Dashboard styling
├── static/js/dashboard.js    Live updates and charts
├── scripts/
│   ├── train_model.py        Calibrate from the command line
│   └── evaluate.py           Detection and false-alarm rates per recording
├── tests/test_spinsense.py   Automated tests
├── data/recordings/          CSV recordings
└── models/                   Saved detector
```

## Data flow

```
Recording (CSV)  →  Features  →  Detector  →  Monitor  →  REST API  →  Dashboard
```

## Setup

```
python -m pip install -r requirements.txt
```

## Run

```
python app.py
```

The dashboard opens automatically in the default web browser at http://127.0.0.1:5000.

1. **Calibrate:** upload a recording of normal operation (at least 20 seconds).
2. **Monitor:** upload the recording to check.

## Recording format

CSV with a time column and x, y, z acceleration columns. Phyphox exports
(`Time (s)`, `Acceleration x (m/s^2)`, …) and ESP32 files (`time_s, x, y, z` in g) are both supported.

## Other commands

| Task                         | Command                                                    |
|------------------------------|------------------------------------------------------------|
| Run the tests                | `python -m pytest`                                         |
| Calibrate from the terminal  | `python scripts/train_model.py data/recordings/normal.csv` |
| Evaluate all recordings      | `python scripts/evaluate.py`                               |

## API

| Method | Endpoint          | Description                                 |
|--------|-------------------|---------------------------------------------|
| GET    | `/api/state`      | Current state                               |
| POST   | `/api/calibrate`  | Upload a normal recording and calibrate     |
| POST   | `/api/recording`  | Upload a recording to monitor               |
| POST   | `/api/step`       | Analyse the next second of the recording    |
| POST   | `/api/reset`      | Clear history and alerts                    |
