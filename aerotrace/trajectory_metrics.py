"""Exact-time position and commanded-path error in a common metric frame."""
import math
from statistics import median


def trajectory_profile(samples, *, frame, clock, reset_counter_fields=()):
    """Summarize one timestamped estimate stream without a truth comparison.

    Samples use integer nanoseconds and NED position components in metres.
    Per-axis coverage is summarized independently. Path lengths use only
    adjacent records with valid required components and unchanged supplied
    reset counters; gaps and reset boundaries are never bridged.
    """
    if not isinstance(frame, str) or not frame.strip() or not isinstance(clock, str) or not clock.strip():
        raise ValueError('frame and clock must be nonempty strings')
    if not isinstance(reset_counter_fields, (tuple, list)):
        raise ValueError('reset_counter_fields must be a sequence')
    fields = tuple(reset_counter_fields)
    if any(not isinstance(field, str) or not field for field in fields) or len(set(fields)) != len(fields):
        raise ValueError('reset counter field names must be unique nonempty strings')
    indexed = []
    previous_time = None
    for sample in samples:
        timestamp = sample['time_ns']
        position = sample['position_m']
        counters = sample.get('reset_counters', {})
        if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp < 0:
            raise ValueError('timestamps must be nonnegative integer nanoseconds')
        if previous_time is not None and timestamp <= previous_time:
            raise ValueError('timestamps must be strictly increasing')
        if not isinstance(position, (tuple, list)) or len(position) != 3:
            raise ValueError('position_m must contain three coordinates or None')
        clean = []
        for value in position:
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
                raise ValueError('coordinates must be finite numbers or None')
            clean.append(value)
        if not isinstance(counters, dict):
            raise ValueError('reset_counters must be a mapping')
        indexed.append((timestamp, tuple(clean), counters))
        previous_time = timestamp

    axis_names = ('north', 'east', 'down')
    axes = {}
    for axis, name in enumerate(axis_names):
        valid_records = [(index, position[axis]) for index, (_, position, _) in enumerate(indexed)
                         if position[axis] is not None]
        values = [value for _, value in valid_records]
        adjacent = []
        for left, right in zip(indexed, indexed[1:]):
            t0, p0, c0 = left
            t1, p1, c1 = right
            if p0[axis] is None or p1[axis] is None:
                continue
            if any(field not in c0 or field not in c1 or c0[field] != c1[field] for field in fields):
                continue
            adjacent.append((t1 - t0, abs(p1[axis] - p0[axis])))
        reset_crossed = False
        if valid_records:
            first_valid, last_valid = valid_records[0][0], valid_records[-1][0]
            reset_crossed = any(
                any(field not in left_counters or field not in right_counters or
                    left_counters[field] != right_counters[field] for field in fields)
                for (_, _, left_counters), (_, _, right_counters) in
                zip(indexed[first_valid:last_valid], indexed[first_valid + 1:last_valid + 1]))
        axes[name] = {
            'valid_sample_count': len(values),
            'min_m': min(values) if values else None,
            'max_m': max(values) if values else None,
            'range_m': max(values) - min(values) if values else None,
            'first_to_last_displacement_m': (values[-1] - values[0]
                                             if values and not reset_crossed else None),
            'adjacent_pair_count': len(adjacent),
            'observed_total_variation_m': math.fsum(distance for _, distance in adjacent),
        }

    complete_pairs = []
    reset_boundary_pairs = 0
    intervals = []
    for left, right in zip(indexed, indexed[1:]):
        t0, p0, c0 = left
        t1, p1, c1 = right
        intervals.append(t1 - t0)
        reset_changed = any(field in c0 and field in c1 and c0[field] != c1[field] for field in fields)
        if reset_changed:
            reset_boundary_pairs += 1
        if any(value is None for value in p0 + p1):
            continue
        if any(field not in c0 or field not in c1 or c0[field] != c1[field] for field in fields):
            continue
        complete_pairs.append(math.dist(p0, p1))
    return {
        'frame': frame, 'clock': clock, 'position_unit': 'm', 'time_unit': 'ns',
        'alignment': 'single imported estimate stream; no reference truth',
        'sample_count': len(indexed),
        'duration_ns': indexed[-1][0] - indexed[0][0] if len(indexed) > 1 else 0,
        'adjacent_record_count': len(intervals),
        'median_record_interval_ns': median(intervals) if intervals else None,
        'reset_boundary_pair_count': reset_boundary_pairs,
        'axes': axes,
        'complete_3d_adjacent_pair_count': len(complete_pairs),
        'observed_3d_path_length_m': math.fsum(complete_pairs) if complete_pairs else None,
    }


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
