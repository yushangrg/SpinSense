"""Monitoring session: calibration, recording playback, detection and history."""
import threading
from collections import deque
from datetime import datetime
from pathlib import Path

import config
from .detector import SpinDetector
from .features import extract_features, features_table
from .recording import RecordingPlayer, load_recording, split_windows


class Monitor:
    def __init__(self, model_path=config.MODEL_PATH):
        self.model_path = Path(model_path)
        self.detector = SpinDetector.load(self.model_path) if self.model_path.exists() else None
        self.player = None
        self.recording_name = None
        self._lock = threading.Lock()
        self.reset()

    @property
    def calibrated(self):
        return self.detector is not None

    @property
    def ready(self):
        return self.calibrated and self.player is not None

    def reset(self):
        self.history = deque(maxlen=config.HISTORY_LENGTH)
        self.alerts = deque(maxlen=config.ALERT_LIMIT)
        self.scorecard = {}
        self.latest = None
        self.latest_window = None

    def calibrate(self, file, name):
        """Train the detector on a recording of normal operation and save it."""
        windows = split_windows(load_recording(file))
        if len(windows) < config.MIN_CALIBRATION_SECONDS:
            raise ValueError(
                f"Calibration needs at least {config.MIN_CALIBRATION_SECONDS} seconds of normal "
                f"data; this recording has {len(windows)}.")
        detector = SpinDetector().fit(features_table(windows), source=name)
        detector.save(self.model_path)
        with self._lock:
            self.detector = detector
            self.reset()

    def use_recording(self, file, name):
        """Load a recording to monitor, replayed one window per step."""
        player = RecordingPlayer(load_recording(file))
        with self._lock:
            self.player = player
            self.recording_name = name
            self.reset()

    def clear(self):
        with self._lock:
            self.reset()

    def step(self):
        """Process the next window of the recording and return the updated state."""
        with self._lock:
            if not self.ready:
                raise RuntimeError("Calibrate SpinSense and load a recording first.")
            window = self.player.next_window()
            features = extract_features(window)
            result = self.detector.check(features)

            reading = {
                "time": datetime.now().strftime("%H:%M:%S"),
                "data": self.recording_name,
                "status": result.status,
                "rms": round(features["rms_total"], 4),
                "score": round(result.score, 3),
                "dominant_hz": round(features["dominant_hz"], 1),
                "isolation_forest": result.model_flag,
                "threshold_check": result.threshold_flag,
            }
            self.history.append(reading)
            self.latest = reading
            self.latest_window = window
            if result.status != "Healthy":
                self.alerts.appendleft(reading)

            seconds, flagged = self.scorecard.get(self.recording_name, (0, 0))
            self.scorecard[self.recording_name] = (seconds + 1, flagged + (result.status != "Healthy"))
            return self._state()

    def state(self):
        with self._lock:
            return self._state()

    def _state(self):
        calibration = None
        thresholds = None
        if self.calibrated:
            calibration = {
                "recording": self.detector.trained_on,
                "seconds": self.detector.trained_seconds,
                "trained_at": self.detector.trained_at,
            }
            thresholds = {"score": round(self.detector.score_threshold, 3),
                          "rms": round(self.detector.rms_threshold, 4)}

        window = None
        if self.latest_window is not None:
            window = {column: self.latest_window[column].round(4).tolist()
                      for column in ["time_s", "x", "y", "z"]}

        return {
            "calibrated": self.calibrated,
            "ready": self.ready,
            "calibration": calibration,
            "thresholds": thresholds,
            "recording": self.recording_name,
            "spin_hz": round(config.SPIN_HZ, 1),
            "latest": self.latest,
            "window": window,
            "history": [{"time": r["time"], "score": r["score"]} for r in self.history],
            "alerts": list(self.alerts)[:10],
            "alert_count": len(self.alerts),
            "scorecard": [
                {"data": name, "seconds": seconds, "flagged_pct": round(100 * flagged / seconds, 1)}
                for name, (seconds, flagged) in self.scorecard.items()
            ],
        }
