"""
Anomaly detection trained on normal data only.

Two independent detectors are combined:
    Isolation Forest  - multivariate model on the feature vector
    RMS threshold     - lightweight rule suitable for the ESP32
Status is Healthy (no flags), Warning (one flag) or Fault (both flags).
"""
from dataclasses import dataclass
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

import config

STATUSES = ["Healthy", "Warning", "Fault"]


@dataclass
class CheckResult:
    score: float
    model_flag: bool
    threshold_flag: bool
    status: str


class SpinDetector:
    def __init__(self):
        self.model = None
        self.score_threshold = None
        self.rms_threshold = None
        self.trained_on = None
        self.trained_seconds = 0
        self.trained_at = None

    def fit(self, normal_features: pd.DataFrame, source="unknown"):
        X = normal_features[config.MODEL_FEATURES]
        self.model = IsolationForest(n_estimators=200, contamination=0.01, random_state=42)
        self.model.fit(X)

        scores = -self.model.score_samples(X)
        self.score_threshold = float(np.percentile(scores, config.SCORE_PERCENTILE))

        rms = normal_features["rms_total"]
        self.rms_threshold = float(rms.mean() + config.THRESHOLD_STD * rms.std())

        self.trained_on = source
        self.trained_seconds = len(normal_features)
        self.trained_at = datetime.now().strftime("%d/%m/%Y %H:%M")
        return self

    def check(self, features: dict) -> CheckResult:
        row = pd.DataFrame([features])[config.MODEL_FEATURES]
        score = float(-self.model.score_samples(row)[0])
        model_flag = score > self.score_threshold
        threshold_flag = features["rms_total"] > self.rms_threshold
        status = STATUSES[int(model_flag) + int(threshold_flag)]
        return CheckResult(score, bool(model_flag), bool(threshold_flag), status)

    def save(self, path=config.MODEL_PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path=config.MODEL_PATH):
        return joblib.load(path)
