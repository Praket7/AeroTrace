"""Import a strictly specified camera calibration JSON document."""
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path


class CalibrationError(ValueError):
    """The calibration file is malformed or outside the supported contract."""


def _object(value, keys, name):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise CalibrationError(f'{name} must contain exactly {", ".join(keys)}')
    return value


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise CalibrationError(f'{name} must be a nonempty string')
    return value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalibrationError(f'{name} must be a finite number')
    try:
        valid = math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise CalibrationError(f'{name} must be a finite number')
    return value


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CalibrationError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def load_calibration(path):
    """Load and validate a v1 JSON file; return its data and source SHA-256."""
    try:
        raw = Path(path).read_bytes()
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(CalibrationError(f'invalid number: {value}')))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CalibrationError(f'cannot read calibration JSON: {exc}') from exc
    _object(data, ('schema_version', 'image', 'intrinsics', 'distortion', 'provenance'), 'root')
    if type(data['schema_version']) is not int or data['schema_version'] != 1:
        raise CalibrationError('unsupported schema_version')
    image = _object(data['image'], ('width_px', 'height_px'), 'image')
    for key in image:
        if type(image[key]) is not int or image[key] <= 0:
            raise CalibrationError(f'{key} must be a positive integer')
    intrinsics = _object(data['intrinsics'], ('fx_px', 'fy_px', 'cx_px', 'cy_px'), 'intrinsics')
    for key, value in intrinsics.items():
        _number(value, key)
    if intrinsics['fx_px'] <= 0 or intrinsics['fy_px'] <= 0:
        raise CalibrationError('focal lengths must be positive')
    distortion = _object(data['distortion'], ('model', 'coefficients'), 'distortion')
    if distortion['model'] != 'opencv_brown_conrady_5':
        raise CalibrationError('unsupported distortion model')
    coefficients = distortion['coefficients']
    if not isinstance(coefficients, list) or len(coefficients) != 5:
        raise CalibrationError('distortion coefficients must contain exactly five numbers')
    for value in coefficients:
        _number(value, 'distortion coefficient')
    provenance = _object(data['provenance'], ('camera_id', 'source', 'calibrated_at', 'method'), 'provenance')
    for key, value in provenance.items():
        _text(value, key)
    try:
        timestamp = datetime.fromisoformat(provenance['calibrated_at'].replace('Z', '+00:00'))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError('timezone required')
    except ValueError as exc:
        raise CalibrationError('calibrated_at must be an ISO 8601 timestamp with timezone') from exc
    return {'calibration': data, 'source_sha256': hashlib.sha256(raw).hexdigest()}
