"""Bounded interpolation for timestamped poses in one declared clock domain.

Position is in metres and orientation is an (x, y, z, w) unit quaternion.
Callers must keep samples in timestamp order and change ``segment_id`` at every
clock/reset discontinuity. No samples are extrapolated.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PoseSample:
    timestamp_ns: int
    position_m: tuple[float, float, float]
    orientation_xyzw: tuple[float, float, float, float]
    frame_id: str
    segment_id: str | int


def _finite_vector(values, size, name):
    if (not isinstance(values, (tuple, list)) or len(values) != size or
            any(isinstance(value, bool) or not isinstance(value, (int, float)) or
                not math.isfinite(value) for value in values)):
        raise ValueError(f'{name} must contain {size} finite numbers')
    return tuple(float(value) for value in values)


def _validated_sample(sample):
    if not isinstance(sample, PoseSample):
        raise ValueError('samples must be PoseSample values')
    if type(sample.timestamp_ns) is not int or sample.timestamp_ns < 0:
        raise ValueError('timestamp_ns must be a nonnegative integer')
    position = _finite_vector(sample.position_m, 3, 'position_m')
    quaternion = _finite_vector(sample.orientation_xyzw, 4, 'orientation_xyzw')
    norm = math.sqrt(sum(value * value for value in quaternion))
    if not math.isclose(norm, 1.0, rel_tol=0.0, abs_tol=1e-6):
        raise ValueError('orientation_xyzw must be a unit quaternion')
    if not isinstance(sample.frame_id, str) or not sample.frame_id.strip():
        raise ValueError('frame_id must be a nonempty string')
    if (not isinstance(sample.segment_id, (str, int)) or isinstance(sample.segment_id, bool)
            or (isinstance(sample.segment_id, str) and not sample.segment_id.strip())):
        raise ValueError('segment_id must be a nonempty string or integer')
    return PoseSample(sample.timestamp_ns, position, quaternion, sample.frame_id, sample.segment_id)


def _slerp_shortest(left, right, amount):
    """Spherical interpolation, flipping the second quaternion for the short arc."""
    dot = sum(a * b for a, b in zip(left, right))
    if dot < 0.0:
        right = tuple(-value for value in right)
        dot = -dot
    dot = min(1.0, max(-1.0, dot))
    if dot > 0.9995:
        result = tuple(a + amount * (b - a) for a, b in zip(left, right))
    else:
        angle = math.acos(dot)
        denominator = math.sin(angle)
        a_weight = math.sin((1.0 - amount) * angle) / denominator
        b_weight = math.sin(amount * angle) / denominator
        result = tuple(a_weight * a + b_weight * b for a, b in zip(left, right))
    norm = math.sqrt(sum(value * value for value in result))
    return tuple(value / norm for value in result)


def interpolate_pose(samples, timestamp_ns, *, max_sample_age_ns):
    """Interpolate a pose at ``timestamp_ns`` using a bounded same-segment pair.

    ``max_sample_age_ns`` bounds the distance from the query to *each* bracketing
    sample. Exact timestamp matches are returned directly. Requests outside the
    sample range, across different segment IDs, or across different frames fail.
    """
    if type(timestamp_ns) is not int or timestamp_ns < 0:
        raise ValueError('timestamp_ns must be a nonnegative integer')
    if type(max_sample_age_ns) is not int or max_sample_age_ns < 0:
        raise ValueError('max_sample_age_ns must be a nonnegative integer')
    if not isinstance(samples, (tuple, list)) or not samples:
        raise ValueError('samples must be a nonempty sequence')
    checked = tuple(_validated_sample(sample) for sample in samples)
    times = tuple(sample.timestamp_ns for sample in checked)
    if any(right <= left for left, right in zip(times, times[1:])):
        raise ValueError('sample timestamps must be strictly increasing')
    for sample in checked:
        if sample.timestamp_ns == timestamp_ns:
            return sample
    for left, right in zip(checked, checked[1:]):
        if left.timestamp_ns < timestamp_ns < right.timestamp_ns:
            if left.segment_id != right.segment_id:
                raise ValueError('cannot interpolate across a reset or segment boundary')
            if left.frame_id != right.frame_id:
                raise ValueError('cannot interpolate across different frames')
            if (timestamp_ns - left.timestamp_ns > max_sample_age_ns or
                    right.timestamp_ns - timestamp_ns > max_sample_age_ns):
                raise ValueError('bracketing sample exceeds configured freshness')
            amount = (timestamp_ns - left.timestamp_ns) / (right.timestamp_ns - left.timestamp_ns)
            position = tuple(a + amount * (b - a) for a, b in zip(left.position_m, right.position_m))
            orientation = _slerp_shortest(left.orientation_xyzw, right.orientation_xyzw, amount)
            return PoseSample(timestamp_ns, position, orientation, left.frame_id, left.segment_id)
    raise ValueError('cannot extrapolate beyond available pose samples')
