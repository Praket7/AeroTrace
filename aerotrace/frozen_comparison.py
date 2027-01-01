"""Metrics for matched scalar policy outputs in frozen-input replay."""
import math


def scalar_metrics(comparisons, *, threshold):
    """Summarize absolute scalar deviation; threshold uses strict greater-than.

    Outputs must be finite real numbers, in the same caller-declared unit.
    Empty comparisons return None for aggregate metrics and disagreement time.
    """
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or threshold < 0:
        raise ValueError('threshold must be finite and nonnegative')
    deviations = []
    first = None
    for result in comparisons:
        values = (result.baseline_output, result.perturbed_output)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError('outputs must be finite scalar numbers')
        deviation = abs(values[0] - values[1])
        if not math.isfinite(deviation):
            raise ValueError('output deviation must be finite')
        deviations.append(deviation)
        if first is None and deviation > threshold:
            first = result.sim_time_ns
    return {'sample_count': len(deviations),
            'mean_absolute_deviation': math.fsum(x / len(deviations) for x in deviations) if deviations else None,
            'max_absolute_deviation': max(deviations) if deviations else None,
            'first_disagreement_sim_time_ns': first}
