"""Calibrate the SpinSense detector on recordings of normal operation and save it."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from spinsense.detector import SpinDetector
from spinsense.features import features_table
from spinsense.recording import load_recording, split_windows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", nargs="+", help="CSV recordings of normal operation")
    args = parser.parse_args()

    windows = []
    for file in args.recordings:
        windows += split_windows(load_recording(file))
    if len(windows) < config.MIN_CALIBRATION_SECONDS:
        sys.exit(f"Need at least {config.MIN_CALIBRATION_SECONDS} s of normal data; got {len(windows)} s.")

    names = ", ".join(Path(file).name for file in args.recordings)
    detector = SpinDetector().fit(features_table(windows), source=names)
    detector.save()

    print(f"Calibrated on {len(windows)} s of normal data from {names}.")
    print(f"Isolation Forest threshold : {detector.score_threshold:.3f}")
    print(f"RMS threshold              : {detector.rms_threshold:.4f} g")
    print(f"Saved to {config.MODEL_PATH}")


if __name__ == "__main__":
    main()
