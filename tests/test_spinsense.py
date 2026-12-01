import io

import numpy as np
import pandas as pd
import pytest

import config
from app import create_app
from spinsense.detector import SpinDetector
from spinsense.features import extract_features, features_table
from spinsense.recording import RecordingPlayer, load_recording, split_windows


def make_recording_csv(seconds, amplitude=0.05, seed=0):
    """Build a phyphox-style CSV (m/s^2, uneven timing) of a spinning drum."""
    rng = np.random.default_rng(seed)
    t = np.cumsum(rng.uniform(0.004, 0.006, int(seconds * 200)))
    angle = 2 * np.pi * config.SPIN_HZ * t
    g = 9.81
    frame = pd.DataFrame({
        "Time (s)": t,
        "Acceleration x (m/s^2)": g * (amplitude * np.sin(angle) + rng.normal(0, 0.02, len(t))),
        "Acceleration y (m/s^2)": g * (amplitude * np.cos(angle) + rng.normal(0, 0.02, len(t))),
        "Acceleration z (m/s^2)": g * (1 + rng.normal(0, 0.02, len(t))),
    })
    return frame.to_csv(index=False)


def windows_from(csv_text):
    return split_windows(load_recording(io.StringIO(csv_text)))


@pytest.fixture(scope="module")
def detector():
    return SpinDetector().fit(features_table(windows_from(make_recording_csv(120, seed=1))), "normal")


@pytest.fixture
def client(tmp_path):
    return create_app(model_path=tmp_path / "detector.joblib").test_client()


def test_stationary_machine_has_zero_vibration():
    n = config.SAMPLE_RATE
    still = pd.DataFrame({"time_s": np.arange(n) / n, "x": 0.0, "y": 0.0, "z": 1.0})
    assert extract_features(still)["rms_total"] == 0


def test_stronger_vibration_gives_higher_rms():
    normal = extract_features(windows_from(make_recording_csv(2, 0.05))[0])["rms_total"]
    strong = extract_features(windows_from(make_recording_csv(2, 0.15))[0])["rms_total"]
    assert strong > normal


def test_dominant_frequency_matches_drum_speed():
    features = extract_features(windows_from(make_recording_csv(2))[0])
    assert abs(features["dominant_hz"] - config.SPIN_HZ) <= 2


def test_recording_is_resampled_and_converted_to_g():
    recording = load_recording(io.StringIO(make_recording_csv(3)))
    assert list(recording.columns) == ["time_s", "x", "y", "z"]
    assert abs(recording["z"].mean() - 1.0) < 0.01
    assert len(RecordingPlayer(recording).next_window()) == config.SAMPLE_RATE


def test_detector_flags_fault_and_rarely_flags_normal(detector):
    faulty = [detector.check(extract_features(w)) for w in windows_from(make_recording_csv(30, 0.15, seed=2))]
    normal = [detector.check(extract_features(w)) for w in windows_from(make_recording_csv(100, seed=3))]
    assert all(r.status == "Fault" for r in faulty)
    assert sum(r.status != "Healthy" for r in normal) <= 10


def test_dashboard_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"SpinSense" in response.data


def test_monitoring_requires_calibration_and_recording(client):
    assert client.get("/api/state").get_json()["calibrated"] is False
    assert client.post("/api/step").status_code == 409


def test_calibrate_then_monitor_a_recording(client):
    calibration = {"file": (io.BytesIO(make_recording_csv(30).encode()), "normal.csv")}
    state = client.post("/api/calibrate", data=calibration, content_type="multipart/form-data").get_json()
    assert state["calibrated"] is True

    recording = {"file": (io.BytesIO(make_recording_csv(5, 0.15, seed=4).encode()), "unbalanced.csv")}
    client.post("/api/recording", data=recording, content_type="multipart/form-data")
    state = client.post("/api/step").get_json()
    assert state["latest"]["status"] == "Fault"
    assert state["recording"] == "unbalanced.csv"


def test_calibration_rejects_short_recordings(client):
    short = {"file": (io.BytesIO(make_recording_csv(5).encode()), "short.csv")}
    response = client.post("/api/calibrate", data=short, content_type="multipart/form-data")
    assert response.status_code == 400
