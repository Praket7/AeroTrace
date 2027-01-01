"""Version 1 contract for trusted local policy callables, not a sandbox."""
import math
from copy import deepcopy

VERSION = 1


def _object(value, keys, name):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f'{name} must contain exactly {sorted(keys)}')


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{name} must be a nonempty string')


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{name} must be a finite number')
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f'{name} must be a finite number')
    return value


def _version(value):
    if type(value) is not int or value != VERSION:
        raise ValueError('unsupported contract version')


def validate_manifest(manifest):
    _object(manifest, ('version', 'name', 'model_version', 'inputs', 'update_rate_hz',
                       'dependencies', 'privileged_simulator_state'), 'manifest')
    _version(manifest['version'])
    for key in ('name', 'model_version'):
        _text(manifest[key], key)
    if _number(manifest['update_rate_hz'], 'update_rate_hz') <= 0:
        raise ValueError('update_rate_hz must be positive')
    deps = manifest['dependencies']
    if not isinstance(deps, list) or any(not isinstance(x, str) or not x.strip() for x in deps):
        raise ValueError('dependencies must be a list of nonempty strings')
    privileged = manifest['privileged_simulator_state']
    if type(privileged) is not bool:
        raise ValueError('privileged_simulator_state must be boolean')
    expected = ['camera', 'simulator_state'] if privileged else ['camera']
    if manifest['inputs'] != expected:
        raise ValueError('inputs must match declared privileges')


def privilege_disclosure(manifest):
    """Snapshot the validated declaration for inclusion in a run manifest."""
    validate_manifest(manifest)
    return {'inputs': list(manifest['inputs']),
            'privileged_simulator_state': manifest['privileged_simulator_state']}


def invoke(policy, manifest, request, limits_m_s):
    """Validate, invoke synchronously, and validate an independent response snapshot."""
    if not callable(policy):
        raise ValueError('policy must be callable')
    validate_manifest(manifest)
    _object(request, ('version', 'frame', 'simulator_state') if manifest['privileged_simulator_state']
            else ('version', 'frame'), 'request')
    _version(request['version'])
    frame = request['frame']
    _object(frame, ('frame_id', 'sim_time_ns', 'encoding', 'width_px', 'height_px', 'data'), 'frame')
    _text(frame['frame_id'], 'frame_id')
    if type(frame['sim_time_ns']) is not int or frame['sim_time_ns'] < 0:
        raise ValueError('sim_time_ns must be a nonnegative integer')
    if frame['encoding'] != 'rgb8':
        raise ValueError('only rgb8 frames are supported')
    for key in ('width_px', 'height_px'):
        if type(frame[key]) is not int or frame[key] <= 0:
            raise ValueError(f'{key} must be a positive integer')
    if not isinstance(frame['data'], bytes) or len(frame['data']) != frame['width_px'] * frame['height_px'] * 3:
        raise ValueError('rgb8 data length must match dimensions')
    if manifest['privileged_simulator_state'] and not isinstance(request['simulator_state'], dict):
        raise ValueError('simulator_state must be a dictionary')
    _object(limits_m_s, ('x', 'y', 'z'), 'limits_m_s')
    for axis in ('x', 'y', 'z'):
        if _number(limits_m_s[axis], axis) <= 0:
            raise ValueError('velocity limits must be positive')
    # Keep policy mutation from changing the limits or validated caller input.
    limits = deepcopy(limits_m_s)
    response = deepcopy(policy(deepcopy(request)))
    _object(response, ('version', 'velocity_ned_m_s', 'diagnostics'), 'response')
    _version(response['version'])
    velocity = response['velocity_ned_m_s']
    _object(velocity, ('x', 'y', 'z'), 'velocity_ned_m_s')
    for axis in ('x', 'y', 'z'):
        if abs(_number(velocity[axis], axis)) > limits[axis]:
            raise ValueError(f'{axis} velocity exceeds limit')
    diagnostics = response['diagnostics']
    if not isinstance(diagnostics, dict) or len(diagnostics) > 16:
        raise ValueError('diagnostics must be a dictionary of at most 16 entries')
    for key, value in diagnostics.items():
        _text(key, 'diagnostic key')
        if len(key) > 64 or not isinstance(value, str) or len(value) > 256:
            raise ValueError('diagnostic keys and values exceed contract')
    return response
