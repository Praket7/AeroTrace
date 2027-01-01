"""Camera delivery age and identity-based coverage for a declared interval."""


def camera_metrics(captures, deliveries, *, clock):
    """Measure deliveries against captures after mapping timestamps to one clock.

    Captures are (capture_id, time_ns, uncertainty_ns); deliveries are
    (delivery_id, capture_id, time_ns, uncertainty_ns). Missing times or bounds
    are None. Bounds are conditional absolute errors in nanoseconds.
    """
    if not isinstance(clock, str) or not clock.strip():
        raise ValueError('clock must be a nonempty string')

    def identity(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError('identities must be nonempty strings')

    def timing(timestamp, uncertainty):
        for value in (timestamp, uncertainty):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError('times and uncertainty bounds must be nonnegative integer nanoseconds or None')

    source = {}
    for capture_id, timestamp, uncertainty in captures:
        identity(capture_id)
        timing(timestamp, uncertainty)
        if capture_id in source:
            raise ValueError('duplicate capture identity')
        source[capture_id] = (timestamp, uncertainty)

    seen_deliveries, delivered, rows = set(), set(), []
    repeated = 0
    for delivery_id, capture_id, timestamp, uncertainty in deliveries:
        identity(delivery_id)
        identity(capture_id)
        timing(timestamp, uncertainty)
        if delivery_id in seen_deliveries:
            raise ValueError('duplicate delivery identity')
        if capture_id not in source:
            raise ValueError('delivery references unknown capture')
        seen_deliveries.add(delivery_id)
        is_repeat = capture_id in delivered
        repeated += is_repeat
        delivered.add(capture_id)
        capture_time, capture_uncertainty = source[capture_id]
        age = lower = upper = None
        if capture_time is None or timestamp is None:
            status = 'missing_timestamp'
        elif capture_uncertainty is None or uncertainty is None:
            status = 'missing_uncertainty'
        else:
            age = timestamp - capture_time
            bound = capture_uncertainty + uncertainty
            lower, upper = age - bound, age + bound
            status = 'inconsistent_timing' if upper < 0 else ('uncertain_order' if lower < 0 else 'ok')
        rows.append({'delivery_id': delivery_id, 'capture_id': capture_id,
                     'repeated': is_repeat, 'age_ns': age, 'age_lower_ns': lower,
                     'age_upper_ns': upper, 'status': status})
    dropped = sorted(source.keys() - delivered)
    return {'clock': clock, 'time_unit': 'ns', 'deliveries': rows,
            'capture_count': len(source), 'delivery_count': len(rows),
            'repeated_delivery_count': repeated, 'dropped_capture_ids': dropped,
            'dropped_capture_count': len(dropped)}
