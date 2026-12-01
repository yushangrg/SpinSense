"""Evaluate the saved detector on recordings and report how often each one is flagged."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from spinsense.detector import SpinDetector
from spinsense.features import extract_features
from spinsense.recording import load_recording, split_windows


def recording_files(paths):
    files = []
    for path in map(Path, paths):
        files += sorted(path.glob("*.csv")) if path.is_dir() else [path]
    return files


def evaluate(detector, files):
    rows = []
    for file in files:
        results = [detector.check(extract_features(w)) for w in split_windows(load_recording(file))]
        rows.append({
            "Recording": file.name,
            "Seconds": len(results),
            "Flagged %": 100 * np.mean([r.status != "Healthy" for r in results]),
            "Isolation Forest %": 100 * np.mean([r.model_flag for r in results]),
            "Threshold %": 100 * np.mean([r.threshold_flag for r in results]),
        })
    return pd.DataFrame(rows).round(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", default=[str(config.RECORDINGS_DIR)],
                        help="CSV files or folders (default: data/recordings)")
    parser.add_argument("--csv", help="optional path to save the results table")
    args = parser.parse_args()

    if not config.MODEL_PATH.exists():
        sys.exit("No calibrated detector found. Calibrate on the website or run scripts/train_model.py.")
    files = recording_files(args.paths)
    if not files:
        sys.exit("No CSV recordings found.")

    detector = SpinDetector.load()
    results = evaluate(detector, files)
    print(f"Detector calibrated on: {detector.trained_on}\n")
    print(results.to_string(index=False))
    print("\nNormal recordings: Flagged % is the false-alarm rate. Faulty recordings: the detection rate.")
    if args.csv:
        results.to_csv(args.csv, index=False)
        print(f"Saved to {args.csv}")


if __name__ == "__main__":
    main()
