"""Descriptive effect and uncertainty summaries for matched run outcomes."""
import math


def summarize_pairs(pairs):
    """Summarize complete paired scalars; differences are treatment minus baseline.

    Each row has a unique nonempty ``pair_id``, ``status`` (``complete`` or
    ``failed``), and numeric-or-None ``baseline`` and ``treatment`` values.
    Failed and incomplete rows are counted but excluded. Standard error is the
    sample SD of paired differences divided by sqrt(n); no population interval
    or causal claim is implied.
    """
    if not isinstance(pairs, (list, tuple)):
        raise ValueError('pairs must be a list or tuple')
    ids = set()
    differences = []
    failed = incomplete = 0
    for row in pairs:
        if not isinstance(row, dict) or set(row) != {'pair_id', 'status', 'baseline', 'treatment'}:
            raise ValueError('each pair must contain pair_id, status, baseline and treatment')
        pair_id = row['pair_id']
        if not isinstance(pair_id, str) or not pair_id.strip() or pair_id in ids:
            raise ValueError('pair_id values must be nonempty and unique')
        ids.add(pair_id)
        if row['status'] not in ('complete', 'failed'):
            raise ValueError('pair status must be complete or failed')
        if row['status'] == 'failed':
            failed += 1
            continue
        values = (row['baseline'], row['treatment'])
        if any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)) for v in values):
            raise ValueError('outcomes must be finite numbers or None')
        if any(v is None for v in values):
            incomplete += 1
            continue
        difference = values[1] - values[0]
        if not math.isfinite(difference):
            raise ValueError('paired difference must be finite')
        differences.append(difference)

    count = len(differences)
    mean = math.fsum(differences) / count if count else None
    if count >= 2:
        variance = math.fsum((value - mean) ** 2 for value in differences) / (count - 1)
        sd = math.sqrt(variance)
        se = sd / math.sqrt(count)
        dz = mean / sd if sd else (0.0 if mean == 0 else None)
    else:
        sd = se = dz = None
    return {
        'difference': 'treatment_minus_baseline',
        'pair_count': len(pairs),
        'complete_pairs': count,
        'failed_pairs': failed,
        'incomplete_pairs': incomplete,
        'mean_paired_difference': mean,
        'sample_sd_paired_difference': sd,
        'standard_error_of_mean_difference': se,
        'cohen_dz': dz,
        'effect_size_note': 'Cohen dz uses the sample SD of paired differences; undefined when that SD is zero and the mean difference is nonzero.',
        'uncertainty_note': 'Standard error is descriptive sampling uncertainty, not a confidence interval. Fewer than two complete pairs cannot estimate it; independence, representative sampling and outcome validity are not established.',
    }
