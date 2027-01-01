#!/usr/bin/env python3
"""Calibrate and evaluate the marker detector using separate manifests."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.detector_evaluation import evaluate


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    calibration = Path(sys.argv[1]) if len(sys.argv) > 1 else root / 'fixtures/detector/calibration.json'
    held_out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / 'fixtures/detector/held-out.json'
    try:
        print(json.dumps(evaluate(calibration, held_out), indent=2, allow_nan=False))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        sys.exit(f'detector evaluation failed: {exc}')
