#!/usr/bin/env python3
"""Evaluate fixed OpenCV calibration on held-out chessboard images."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.calibration_import import load_calibration


def evaluate(config, base):
    calibration = load_calibration(base / config['calibration_file'])
    camera = calibration['calibration']
    intr = camera['intrinsics']
    cols, rows = config['inner_corners']
    size = float(config['square_size_m'])
    sigma = float(config['corner_uncertainty_px'])
    if not (type(cols) is int and type(rows) is int and cols >= 3 and rows >= 3
            and math.isfinite(size) and size > 0 and math.isfinite(sigma) and sigma > 0):
        raise ValueError('invalid board dimensions, square size or corner uncertainty')
    k = np.asarray([[intr['fx_px'], 0, intr['cx_px']], [0, intr['fy_px'], intr['cy_px']], [0, 0, 1]], dtype=float)
    d = np.asarray(camera['distortion']['coefficients'], dtype=float)
    if (k.shape != (3, 3) or not np.isfinite(k).all() or k[0, 0] <= 0 or k[1, 1] <= 0
            or not np.allclose(k[2], [0, 0, 1]) or k[0, 1] != 0 or k[1, 0] != 0
            or len(d) not in (4, 5, 8, 12, 14) or not np.isfinite(d).all()):
        raise ValueError('invalid OpenCV camera matrix or distortion coefficients')
    width, height = camera['image']['width_px'], camera['image']['height_px']
    if not all(isinstance(v, int) and v > 0 for v in (width, height)):
        raise ValueError('invalid image size')
    if config['data_kind'] not in ('synthetic', 'measured'):
        raise ValueError('data kind must be synthetic or measured')
    images = config['held_out_images']
    if not isinstance(images, list) or not images or any(not isinstance(x, str) or not x.strip() for x in images) or len(set(images)) != len(images):
        raise ValueError('unique held-out images required')
    obj = np.zeros((cols * rows, 3), np.float32)
    obj[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * size
    reports = []
    for name in images:
        raw = (base / name).read_bytes()
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None or image.shape != (height, width):
            raise ValueError(f'invalid image or image size: {name}')
        found, corners = cv2.findChessboardCorners(image, (cols, rows))
        if not found:
            raise ValueError(f'chessboard not detected: {name}')
        corners = cv2.cornerSubPix(image, corners, (5, 5), (-1, -1),
                                   (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001))
        ok, rvec, tvec = cv2.solvePnP(obj, corners, k, d)
        if not ok:
            raise ValueError(f'pose estimation failed: {name}')
        predicted, _ = cv2.projectPoints(obj, rvec, tvec, k, d)
        residual = corners.reshape(-1, 2).astype(float) - predicted.reshape(-1, 2)
        errors = np.linalg.norm(residual, axis=1)
        reports.append({'image': name, 'sha256': hashlib.sha256(raw).hexdigest(),
                        'residuals_uv_px': residual.tolist(), 'rms_px': float(np.sqrt(np.mean(errors**2))),
                        'max_px': float(np.max(errors))})
    return {'data_kind': config['data_kind'], 'calibration': calibration,
            'corner_uncertainty_px': sigma, 'uncertainty_interpretation': 'user-supplied per-coordinate standard uncertainty; excludes calibration, target and pose uncertainty',
            'pose_estimation': 'fit to corners in each held-out image', 'opencv_version': cv2.__version__, 'images': reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text())
        print(json.dumps(evaluate(config, args.config.parent), indent=2, allow_nan=False))
    except (KeyError, ValueError, TypeError, OSError, cv2.error) as exc:
        parser.exit(2, f'evaluation failed: {exc}\n')


if __name__ == '__main__':
    main()
