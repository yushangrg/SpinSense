"""Feature extraction from one window of accelerometer data."""
import numpy as np
import pandas as pd

import config


def extract_features(window):
    """Return time-domain and frequency-domain features for one window."""
    signal = window[["x", "y", "z"]] - window[["x", "y", "z"]].mean()

    features = {f"rms_{axis}": float(np.sqrt(np.mean(signal[axis] ** 2))) for axis in "xyz"}
    features["rms_total"] = float(np.sqrt(sum(features[f"rms_{axis}"] ** 2 for axis in "xyz")))
    features["peak"] = float(np.sqrt((signal ** 2).sum(axis=1)).max())

    spectrum = np.abs(np.fft.rfft(signal["x"]))
    freqs = np.fft.rfftfreq(len(signal), 1 / config.SAMPLE_RATE)
    features["dominant_hz"] = float(freqs[np.argmax(spectrum[1:]) + 1])

    power = spectrum ** 2
    total = power.sum()
    high = power[freqs > config.HIGH_FREQ_CUTOFF_HZ].sum()
    features["high_freq_ratio"] = float(high / total) if total else 0.0
    return features


def features_table(windows):
    """Return a table of features with one row per window."""
    return pd.DataFrame([extract_features(window) for window in windows])
