"""Exact-time position and commanded-path error in a common metric frame."""
import math


def trajectory_error(actual, reference, *, frame, clock):
    """Compare timestamped 3-D positions; None positions indicate missing data.

    Each input is an iterable of (integer nanoseconds, position or None). The
    caller must first transform both streams to the named frame (metres) and
    clock. Samples are joined by exact time, never interpolated or extrapolated.
    """
    if not isinstance(frame, str) or not frame.strip() or not isinstance(clock, str) or not clock.strip():
        raise ValueError('frame and clock must be nonempty strings')

    def index(samples):
        result = {}
        for timestamp, position in samples:
            if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp < 0:
                raise ValueError('timestamps must be nonnegative integer nanoseconds')
            if timestamp in result:
                raise ValueError('duplicate timestamp')
            if position is not None:
                if not isinstance(position, (tuple, list)) or len(position) != 3:
                    raise ValueError('position must have three coordinates or be None')
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in position):
                    raise ValueError('coordinates must be finite numbers')
                position = tuple(position)
            result[timestamp] = position
        return result

    a, b = index(actual), index(reference)
    rows, distances = [], []
    for timestamp in sorted(a.keys() | b.keys()):
        av, bv = a.get(timestamp), b.get(timestamp)
        if av is None or bv is None:
            rows.append({'time_ns': timestamp, 'error_m': None,
                         'missing_actual': av is None, 'missing_reference': bv is None})
            continue
        delta = tuple(x - y for x, y in zip(av, bv))
        distance = math.hypot(*delta)
        if not math.isfinite(distance):
            raise ValueError('position error must be finite')
        distances.append(distance)
        rows.append({'time_ns': timestamp, 'error_m': distance,
                     'missing_actual': False, 'missing_reference': False})
    count = len(distances)
    return {'frame': frame, 'clock': clock, 'position_unit': 'm', 'time_unit': 'ns',
            'alignment': 'exact timestamp', 'samples': rows,
            'matched_count': count, 'missing_count': len(rows) - count,
            'mean_error_m': math.fsum(d / count for d in distances) if count else None,
            'rmse_m': math.hypot(*distances) / math.sqrt(count) if count else None,
            'max_error_m': max(distances) if count else None}
