"""Loading and replaying recorded vibration data (phyphox phone app or ESP32 CSV)."""
import re

import numpy as np
import pandas as pd

import config

GRAVITY = 9.81


def _find_column(columns, pattern):
    for column in columns:
        if re.search(pattern, column.lower()):
            return column
    raise ValueError(f"No column matching '{pattern}' in {list(columns)}")


def load_recording(file):
    """Read a CSV recording and resample it to time_s, x, y, z in g."""
    raw = pd.read_csv(file)
    time_column = _find_column(raw.columns, r"time")
    axis_columns = {axis: _find_column(raw.columns, rf"(^|[\s_]){axis}($|[\s_(])") for axis in "xyz"}

    t = raw[time_column].to_numpy(dtype=float)
    t = t - t[0]
    even_t = np.arange(0, t[-1], 1 / config.SAMPLE_RATE)

    data = {"time_s": even_t}
    for axis, column in axis_columns.items():
        values = raw[column].to_numpy(dtype=float)
        if "m/s" in column.lower():
            values = values / GRAVITY
        data[axis] = np.interp(even_t, t, values)
    return pd.DataFrame(data)


def split_windows(recording):
    """Split a recording into consecutive, non-overlapping windows."""
    size = config.SAMPLE_RATE * config.WINDOW_SECONDS
    return [recording.iloc[i:i + size].reset_index(drop=True)
            for i in range(0, len(recording) - size + 1, size)]


class RecordingPlayer:
    """Data source that replays a recording window by window, looping at the end."""

    def __init__(self, recording):
        self.windows = split_windows(recording)
        if not self.windows:
            raise ValueError("The recording is shorter than one window.")
        self.position = 0

    def next_window(self):
        window = self.windows[self.position]
        self.position = (self.position + 1) % len(self.windows)
        return window
