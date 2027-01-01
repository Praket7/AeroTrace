"""Summaries for explicitly aligned timestamp streams (integer nanoseconds)."""
from bisect import bisect_left
from statistics import median


def _times(values, name):
    result = list(values)
    if any(type(value) is not int or value < 0 for value in result):
        raise ValueError(f'{name} timestamps must be nonnegative integer nanoseconds')
    if any(right <= left for left, right in zip(result, result[1:])):
        raise ValueError(f'{name} timestamps must be strictly increasing')
    return result


def _nearest_distance(value, ordered):
    index = bisect_left(ordered, value)
    candidates = ordered[max(0, index - 1):min(len(ordered), index + 1)]
    return min(abs(value - candidate) for candidate in candidates)


def audit_stream_alignment(streams, *, max_skew_ns, expected_period_ns=None):
    """Audit camera/action/pose (or other named) streams already in one clock.

    ``streams`` maps names to strictly increasing simulation-clock nanoseconds.
    Nearest-neighbor skew is descriptive and is not an interpolation or pairing
    claim. A gap is counted only against a caller-declared expected period.
    """
    if type(max_skew_ns) is not int or max_skew_ns < 0:
        raise ValueError('max_skew_ns must be a nonnegative integer')
    if not isinstance(streams, dict) or not streams:
        raise ValueError('streams must be a nonempty mapping')
    if expected_period_ns is None:
        expected_period_ns = {}
    if not isinstance(expected_period_ns, dict):
        raise ValueError('expected_period_ns must be a mapping')
    normalized = {name: _times(values, name) for name, values in streams.items()}
    if any(not isinstance(name, str) or not name.strip() for name in normalized):
        raise ValueError('stream names must be nonempty strings')
    for name, period in expected_period_ns.items():
        if name not in normalized or type(period) is not int or period <= 0:
            raise ValueError('expected periods must name a stream and be positive integer nanoseconds')

    all_times = [timestamp for values in normalized.values() for timestamp in values]
    union_start = min(all_times) if all_times else None
    union_end = max(all_times) if all_times else None
    union_span = union_end - union_start if all_times else 0
    report = {}
    for name, values in normalized.items():
        gaps = []
        period = expected_period_ns.get(name)
        if period is not None:
            for left, right in zip(values, values[1:]):
                if right - left > period * 1.5:
                    gaps.append({'start_ns': left, 'end_ns': right,
                                 'duration_ns': right - left,
                                 'missing_periods_estimate': max(0, round((right - left) / period) - 1)})
        peers = {}
        for peer_name, peer_values in normalized.items():
            if peer_name == name:
                continue
            distances = [_nearest_distance(value, peer_values) for value in values] if peer_values else []
            matched = [distance for distance in distances if distance <= max_skew_ns]
            peers[peer_name] = {
                'samples_with_peer': len(matched),
                'sample_coverage_fraction': (len(matched) / len(values)) if values else None,
                'nearest_skew_median_ns': median(distances) if distances else None,
                'nearest_skew_max_ns': max(distances) if distances else None,
                'skew_limit_ns': max_skew_ns,
            }
        start = values[0] if values else None
        end = values[-1] if values else None
        report[name] = {
            'sample_count': len(values), 'start_ns': start, 'end_ns': end,
            'span_ns': end - start if len(values) > 1 else 0 if values else None,
            'union_window_coverage_fraction': ((end - start) / union_span) if values and union_span else (1.0 if values else 0.0),
            'expected_period_ns': period,
            'gap_count': len(gaps), 'estimated_missing_periods': sum(g['missing_periods_estimate'] for g in gaps),
            'gaps': gaps, 'nearest_peer_skew': peers,
        }
    return {'time_unit': 'ns', 'clock_assumption': 'all input timestamps already share one aligned clock',
            'union_start_ns': union_start, 'union_end_ns': union_end,
            'streams': report}
