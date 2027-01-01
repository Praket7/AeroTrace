"""Timing measurements for explicitly clocked capture and delivery inventories."""
from aerotrace.camera_metrics import camera_metrics


def measure(captures, deliveries, *, clock):
    """Measure adjacent capture intervals and delivery ages in input order, in ns."""
    captures, deliveries = list(captures), list(deliveries)
    result = camera_metrics(captures, deliveries, clock=clock)
    intervals = []
    for previous, current in zip(captures, captures[1:]):
        a, b = previous[1], current[1]
        ua, ub = previous[2], current[2]
        value = None if a is None or b is None else b - a
        bound = None if ua is None or ub is None else ua + ub
        intervals.append({'previous_capture_id': previous[0], 'capture_id': current[0],
                          'interval_ns': value,
                          'lower_ns': None if value is None or bound is None else value - bound,
                          'upper_ns': None if value is None or bound is None else value + bound,
                          'status': ('missing_timestamp' if value is None else
                                     'missing_uncertainty' if bound is None else
                                     'non_increasing' if value + bound <= 0 else
                                     'uncertain_order' if value - bound <= 0 else 'ok')})
    result['capture_intervals'] = intervals
    return result
