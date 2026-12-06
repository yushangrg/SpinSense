"""
Prepare washing machine recordings for SpinSense from the LARCO dataset.

Fetches only the needed cycles from inside the LARCO archives on Zenodo (HTTP range requests,
no 13.5 GB download), extracts the spin phase from the top accelerometer, resamples it to
200 Hz and saves SpinSense recordings (time_s, x, y, z in g) in data/recordings/.

Dataset: Jasiunas, Z. et al. "LARCO - Household Laundry Appliance Resource Consumption and
Operation Dataset", Zenodo, doi:10.5281/zenodo.19666168. Licence: CC BY 4.0.
Changes made: cycle subset, spin phase only, top sensor only, resampled to 200 Hz.
"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from remotezip import RemoteIOError, RemoteZip

import config

RECORD_URL = "https://zenodo.org/records/19666168/files"
GENERAL_URL = f"{RECORD_URL}/general.zip?download=1"
VIBRATIONS_URL = f"{RECORD_URL}/vibrations.zip?download=1"
RAW_DIR = config.PROJECT_ROOT / "data" / "raw" / "larco"

HEALTHY_UNIT = "becken_BWM5381IX"
FAULTY_UNIT = "becken-flt_BWM5381IX"

# Same washing machine model; the "flt" unit is marked faulty in the dataset.
# All cycles below spin at 800 rpm, so healthy and faulty data are directly comparable.
RECORDINGS = {
    "larco_healthy_train.csv": (HEALTHY_UNIT, ["warm_fast-45_40_0", "warm_fast-45_40_2",
                                               "warm_sport_40_0", "warm_mix_40_0", "warm_mix_40_2"]),
    "larco_healthy_test.csv": (HEALTHY_UNIT, ["warm_sport_40_2"]),
    "larco_faulty_test.csv": (FAULTY_UNIT, ["warm_fast-45_40_2", "warm_sport_40_2", "warm_mix_40_2"]),
}

SENSOR = "top"
GLITCH_G = 2.2          # the sensor saturates at about 2.19 g; larger values are glitches
LABEL_GAP_S = 1.5
MIN_SEGMENT_S = 2.0


def open_archive(url):
    try:
        return RemoteZip(url, timeout=120)
    except RemoteIOError as error:
        sys.exit(f"Could not open {url}. Check that you are online.\nDetails: {error}")


def find_member(archive, basename):
    for name in archive.namelist():
        if name.endswith("/" + basename) or name == basename:
            return name
    raise FileNotFoundError(f"{basename} is not in the archive")


def cached_member(archive, basename):
    """Bytes of one archive member, downloaded once into data/raw/larco/."""
    path = RAW_DIR / basename
    if not path.exists():
        data = archive.read(find_member(archive, basename))
        path.write_bytes(data)
        print(f"    downloaded {basename} ({len(data) / 1e6:.1f} MB)")
    return path.read_bytes()


def to_seconds(values):
    if pd.api.types.is_numeric_dtype(values):
        return values.to_numpy(dtype=float)
    return pd.to_datetime(values, utc=True).astype("int64").to_numpy() / 1e9


def spin_spans(labels):
    """(start, end) times in seconds of each continuous spin phase."""
    t = to_seconds(labels["timestamp"])
    spinning = labels["centrifuge_label"].fillna(0).to_numpy() == 1
    spans, start, last = [], None, None
    for second, spin in zip(t, spinning):
        if spin and start is not None and second - last <= LABEL_GAP_S:
            last = second
            continue
        if start is not None:
            spans.append((start, last + 1))
            start = None
        if spin:
            start = last = second
    if start is not None:
        spans.append((start, last + 1))
    return spans


def extract_spin(labels, vibration):
    """Top-sensor x, y, z during each spin phase, resampled to an even rate."""
    columns = [f"{SENSOR}.{axis}" for axis in "xyz"]
    t = to_seconds(vibration["timestamp"])
    values = vibration[columns].to_numpy(dtype=float)
    keep = np.isfinite(values).all(axis=1) & (np.abs(values) <= GLITCH_G).all(axis=1)
    t, values = t[keep], values[keep]
    order = np.argsort(t)
    t, values = t[order], values[order]

    segments = []
    for start, end in spin_spans(labels):
        inside = (t >= start) & (t < end)
        if inside.sum() < 2 or t[inside][-1] - t[inside][0] < MIN_SEGMENT_S:
            continue
        seg_t, seg_v = t[inside], values[inside]
        grid = np.arange(seg_t[0], seg_t[-1], 1 / config.SAMPLE_RATE)
        segments.append(np.column_stack([np.interp(grid, seg_t, seg_v[:, i]) for i in range(3)]))
    return segments


def build_recording(general, vibrations, unit, settings):
    segments = []
    for setting in settings:
        cycle = f"wm_{unit}_{setting}"
        labels = pd.read_csv(io.BytesIO(cached_member(general, f"{cycle}.csv")),
                             usecols=["timestamp", "centrifuge_label"])
        vibration = pd.read_parquet(io.BytesIO(cached_member(vibrations, f"{cycle}_acc.parquet")))
        cycle_segments = extract_spin(labels, vibration)
        seconds = sum(len(s) for s in cycle_segments) / config.SAMPLE_RATE
        print(f"  {cycle}: {len(cycle_segments)} spin phase(s), {seconds:.0f} s")
        segments += cycle_segments

    if not segments:
        raise RuntimeError(f"No spin data found for {unit}.")
    data = np.vstack(segments)
    return pd.DataFrame({
        "time_s": (np.arange(len(data)) / config.SAMPLE_RATE).round(3),
        "x": data[:, 0].round(4),
        "y": data[:, 1].round(4),
        "z": data[:, 2].round(4),
    })


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

    print("Opening the LARCO archives on Zenodo...")
    with open_archive(GENERAL_URL) as general, open_archive(VIBRATIONS_URL) as vibrations:
        for filename, (unit, settings) in RECORDINGS.items():
            print(f"\n{filename}")
            recording = build_recording(general, vibrations, unit, settings)
            path = config.RECORDINGS_DIR / filename
            recording.to_csv(path, index=False)
            print(f"  saved {len(recording) / config.SAMPLE_RATE:.0f} s of spin data to {path}")

    print("\nDone. Data: LARCO dataset (CC BY 4.0), doi:10.5281/zenodo.19666168")


if __name__ == "__main__":
    main()