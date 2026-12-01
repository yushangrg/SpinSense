"""Project-wide settings for SpinSense."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
RECORDINGS_DIR = PROJECT_ROOT / "data" / "recordings"
MODEL_PATH = PROJECT_ROOT / "models" / "detector.joblib"

# Sensor
SAMPLE_RATE = 200            # Hz
WINDOW_SECONDS = 1

# Washing machine spin cycle
SPIN_RPM = 1000
SPIN_HZ = SPIN_RPM / 60

# Features and detection
MODEL_FEATURES = ["rms_x", "rms_y", "rms_z", "peak", "high_freq_ratio"]
HIGH_FREQ_CUTOFF_HZ = 40
THRESHOLD_STD = 3
SCORE_PERCENTILE = 99
MIN_CALIBRATION_SECONDS = 20

# Web dashboard
HISTORY_LENGTH = 120         # seconds shown on the score chart
ALERT_LIMIT = 50
HOST = "127.0.0.1"
PORT = 5000
OPEN_BROWSER = True
