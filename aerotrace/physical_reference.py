"""Scalar held-out residual summaries; no physical validation is implied."""
import math


def summarize(samples, envelope):
    """Summarize paired values already aligned in time, units and frame.

    Uncertainties are independent standard uncertainties for each paired value.
    This function does not estimate uncertainty of aggregate statistics.
    """
    if not samples or not envelope:
        raise ValueError('samples and envelope are required')
    for key, bounds in envelope.items():
        if (len(bounds) != 2 or not all(math.isfinite(x) for x in bounds)
                or bounds[0] > bounds[1]):
            raise ValueError(f'invalid bounds for {key}')
    residuals, uncertainties, outside = [], [], []
    for sample in samples:
        try:
            value, reference = sample['value'], sample['reference']
            u_value, u_reference = sample['u_value'], sample['u_reference']
            conditions = sample['conditions']
            values = (value, reference, u_value, u_reference)
            if (not all(math.isfinite(x) for x in values)
                    or u_value < 0 or u_reference < 0):
                raise ValueError('invalid value or standard uncertainty')
            if set(conditions) != set(envelope):
                raise ValueError('conditions must match the declared envelope')
            if not all(math.isfinite(x) for x in conditions.values()):
                raise ValueError('invalid condition')
            residuals.append(value - reference)
            uncertainties.append(math.hypot(u_value, u_reference))
            outside.append(any(not (bounds[0] <= conditions[key] <= bounds[1])
                               for key, bounds in envelope.items()))
        except (KeyError, TypeError) as exc:
            raise ValueError('malformed sample') from exc
    return {
        'count': len(samples),
        'mean_residual': sum(residuals) / len(residuals),
        'rmse': math.sqrt(sum(r * r for r in residuals) / len(residuals)),
        'sample_residuals': residuals,
        'sample_standard_uncertainties': uncertainties,
        'outside_envelope': outside,
    }
