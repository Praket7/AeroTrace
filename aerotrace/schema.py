"""Strict v1 JSON-compatible recording records. See docs/schemas.md."""
import math
import json
import re
from datetime import datetime

VERSION = 1

class ValidationError(ValueError):
    """A record does not satisfy the v1 contract."""

def _object(value, required, optional=()):
    if not isinstance(value, dict):
        raise ValidationError('expected object')
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValidationError(f'missing fields {sorted(missing)}; unknown fields {sorted(extra)}')

def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError('expected nonempty string')

def _integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValidationError(f'expected integer >= {minimum}')

def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError('expected finite number')
    try:
        finite = math.isfinite(value)
    except OverflowError as exc:
        raise ValidationError('expected finite number') from exc
    if not finite:
        raise ValidationError('expected finite number')

def _vector(value, size):
    if not isinstance(value, list) or len(value) != size:
        raise ValidationError(f'expected array of {size} numbers')
    for item in value:
        _number(item)

def _utc(value):
    _text(value)
    if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z', value):
        raise ValidationError('expected UTC RFC 3339 timestamp ending in Z')
    try:
        datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError as exc:
        raise ValidationError('invalid UTC timestamp') from exc

def _stamp(value):
    _object(value, ('sim_time_ns', 'source_clock', 'source_time_ns', 'arrival_utc', 'alignment_uncertainty_ns'))
    _text(value['source_clock'])
    _integer(value['source_time_ns'])
    _utc(value['arrival_utc'])
    # Null means no reliable mapping to the simulation clock.
    if value['sim_time_ns'] is None:
        if value['alignment_uncertainty_ns'] is not None:
            raise ValidationError('unaligned timestamp cannot have mapping uncertainty')
    else:
        _integer(value['sim_time_ns'])
        _integer(value['alignment_uncertainty_ns'])

def validate_camera_configuration(value):
    """Validate a fixed, undistorted pinhole camera configuration."""
    _object(value, ('width_px', 'height_px', 'intrinsics', 'extrinsics',
                    'rate_hz', 'encoding', 'timestamp_convention'))
    for key in ('width_px', 'height_px'):
        _integer(value[key], 1)
        if value[key] > 2**32 - 1: raise ValidationError('image dimension exceeds uint32')
    intrinsics = value['intrinsics']
    _object(intrinsics, ('model', 'fx_px', 'fy_px', 'cx_px', 'cy_px', 'distortion'))
    if intrinsics['model'] != 'pinhole' or intrinsics['distortion'] != 'none':
        raise ValidationError('only undistorted pinhole cameras are supported')
    for key in ('fx_px', 'fy_px', 'cx_px', 'cy_px'): _number(intrinsics[key])
    if intrinsics['fx_px'] <= 0 or intrinsics['fy_px'] <= 0:
        raise ValidationError('focal lengths must be positive')
    extrinsics = value['extrinsics']
    _object(extrinsics, ('body_frame', 'camera_optical_frame', 'position_m', 'orientation_xyzw'))
    for key in ('body_frame', 'camera_optical_frame'): _text(extrinsics[key])
    if extrinsics['body_frame'] == extrinsics['camera_optical_frame']:
        raise ValidationError('body and optical frames must be distinct')
    _vector(extrinsics['position_m'], 3); _vector(extrinsics['orientation_xyzw'], 4)
    if not math.isclose(sum(x*x for x in extrinsics['orientation_xyzw']), 1.0, rel_tol=0, abs_tol=1e-6):
        raise ValidationError('quaternion must be unit length')
    _number(value['rate_hz'])
    if value['rate_hz'] <= 0: raise ValidationError('rate must be positive')
    if value['encoding'] not in ('rgb8', 'bgr8', 'mono8'):
        raise ValidationError('unsupported image encoding')
    if value['timestamp_convention'] not in ('acquisition_start', 'acquisition_midpoint', 'acquisition_end', 'acquisition_unspecified'):
        raise ValidationError('invalid timestamp convention')
    return value

def validate(record):
    """Validate one JSON-compatible record, raising ValidationError on failure."""
    if not isinstance(record, dict):
        raise ValidationError('expected record object')
    try:
        json.dumps(record, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError('record must contain finite JSON values') from exc
    kind = record.get('type')
    if type(record.get('schema_version')) is not int or record['schema_version'] != VERSION:
        raise ValidationError('unsupported schema version')
    common = ('type', 'schema_version')
    if kind == 'run':
        fields = ('run_id', 'scene_id', 'code_revision', 'px4_version', 'gazebo_version', 'world_sha256', 'policy_id', 'started_utc', 'simulation_clock', 'vehicle_parameters', 'camera_configuration', 'perturbation_schedule', 'random_seeds', 'machine')
        _object(record, common + fields)
        for key in fields[:7]: _text(record[key])
        if not re.fullmatch(r'[0-9a-f]{64}', record['world_sha256']): raise ValidationError('invalid world SHA-256')
        _utc(record['started_utc'])
        _text(record['simulation_clock'])
        for key in ('vehicle_parameters', 'random_seeds', 'machine'):
            if not isinstance(record[key], dict): raise ValidationError(f'{key} must be an object')
        validate_camera_configuration(record['camera_configuration'])
        if not isinstance(record['perturbation_schedule'], list): raise ValidationError('perturbation_schedule must be an array')
        for seed in record['random_seeds'].values(): _integer(seed)
    elif kind == 'scene':
        _object(record, common + ('scene_id', 'world_frame', 'length_unit', 'world_sha256'))
        _text(record['scene_id']); _text(record['world_frame'])
        if record['length_unit'] != 'm' or not isinstance(record['world_sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', record['world_sha256']): raise ValidationError('invalid scene units or hash')
    elif kind == 'frame':
        _object(record, common + ('run_id', 'frame_id', 'camera_frame', 'capture', 'delivery', 'artifact', 'role'))
        for key in ('run_id', 'frame_id', 'camera_frame', 'artifact'): _text(record[key])
        if record['role'] not in ('raw', 'delivered', 'observer'): raise ValidationError('invalid frame role')
        _stamp(record['capture']); _stamp(record['delivery'])
        a, b = record['capture']['sim_time_ns'], record['delivery']['sim_time_ns']
        if a is not None and b is not None and b < a: raise ValidationError('delivery precedes capture')
    elif kind == 'pose':
        _object(record, common + ('run_id', 'stamp', 'reference_frame', 'body_frame', 'position_m', 'orientation_xyzw'))
        for key in ('run_id', 'reference_frame', 'body_frame'): _text(record[key])
        _stamp(record['stamp']); _vector(record['position_m'], 3); _vector(record['orientation_xyzw'], 4)
        if not math.isclose(sum(x*x for x in record['orientation_xyzw']), 1.0, abs_tol=1e-6): raise ValidationError('quaternion must be unit length')
    elif kind == 'action':
        _object(record, common + ('run_id', 'stamp', 'policy_id', 'input_frame_id', 'reference_frame', 'velocity_m_s', 'yaw_rate_rad_s'))
        for key in ('run_id', 'policy_id', 'input_frame_id', 'reference_frame'): _text(record[key])
        _stamp(record['stamp']); _vector(record['velocity_m_s'], 3); _number(record['yaw_rate_rad_s'])
    elif kind == 'event':
        _object(record, common + ('run_id', 'stamp', 'event_id', 'severity', 'message'))
        for key in ('run_id', 'event_id', 'message'): _text(record[key])
        if record['severity'] not in ('info', 'warning', 'error'): raise ValidationError('invalid event severity')
        _stamp(record['stamp'])
    else:
        raise ValidationError('unknown record type')
    return record

def enu_to_ned(position_m, ned_origin_enu_m):
    """Transform a point from ENU to NED with a declared NED origin in ENU."""
    _vector(position_m, 3); _vector(ned_origin_enu_m, 3)
    x, y, z = (a-b for a, b in zip(position_m, ned_origin_enu_m))
    return [y, x, -z]

def ned_to_enu(position_m, ned_origin_enu_m):
    """Inverse of enu_to_ned."""
    _vector(position_m, 3); _vector(ned_origin_enu_m, 3)
    n, e, d = position_m
    return [e + ned_origin_enu_m[0], n + ned_origin_enu_m[1], -d + ned_origin_enu_m[2]]

def enu_flu_to_ned_frd(orientation_xyzw):
    """Convert an active body-to-world orientation from ENU/FLU to NED/FRD."""
    _vector(orientation_xyzw, 4)
    if not math.isclose(sum(x*x for x in orientation_xyzw), 1.0, abs_tol=1e-6): raise ValidationError('quaternion must be unit length')
    def mul(a, b):
        x,y,z,w = a; X,Y,Z,W = b
        return [w*X+x*W+y*Z-z*Y, w*Y-x*Z+y*W+z*X, w*Z+x*Y-y*X+z*W, w*W-x*X-y*Y-z*Z]
    s = math.sqrt(0.5)
    return mul(mul([s, s, 0, 0], orientation_xyzw), [1, 0, 0, 0])
