"""Interpolate explicitly paired source/simulation clock observations."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class ClockAnchor:
    source_time_ns: int
    sim_time_ns: int
    uncertainty_ns: int


@dataclass(frozen=True)
class Alignment:
    status: str
    source_clock: str
    source_time_ns: int
    arrival_utc: str
    sim_time_ns: int | None = None
    alignment_uncertainty_ns: int | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ClockMappingEstimate:
    """Affine fit from explicitly paired clock observations (nanoseconds)."""
    status: str
    source_clock: str
    target_clock: str
    source_origin_ns: int | None = None
    target_origin_ns: int | None = None
    slope: float | None = None
    residuals_ns: tuple[int, ...] = ()
    outlier_indices: tuple[int, ...] = ()
    uncertainty_ns: int | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ClockSegment:
    """One contiguous, strictly increasing run in the supplied anchor order."""
    segment_index: int
    start_anchor_index: int
    end_anchor_index: int
    anchors: tuple[ClockAnchor, ...]


@dataclass(frozen=True)
class UnmappedInterval:
    """Adjacent input anchors across which interpolation is deliberately refused."""
    left_anchor_index: int
    right_anchor_index: int
    left_source_time_ns: int
    right_source_time_ns: int
    left_target_time_ns: int
    right_target_time_ns: int
    reason: str


@dataclass(frozen=True)
class Segmentation:
    status: str
    segments: tuple[ClockSegment, ...] = ()
    unmapped_intervals: tuple[UnmappedInterval, ...] = ()
    unmapped_anchor_indices: tuple[int, ...] = ()
    reason: str | None = None


def split_mapping_segments(anchors):
    """Split explicit pairs at non-increasing source or target timestamps.

    Input order is preserved. The adjacency that fails strict monotonicity is
    represented as an unmapped interval; its endpoints are not sorted or
    silently repaired. Each run still needs two anchors before it can interpolate.
    """
    if not isinstance(anchors, (list, tuple)) or any(
            not isinstance(a, ClockAnchor) or any(type(v) is not int or v < 0 for v in
            (a.source_time_ns, a.sim_time_ns, a.uncertainty_ns)) for a in anchors):
        return Segmentation('unsupported', reason='invalid anchor sequence')
    if not anchors:
        return Segmentation('unsupported', reason='empty anchor sequence')

    runs = []
    breaks = []
    start = 0
    for i, (left, right) in enumerate(zip(anchors, anchors[1:])):
        reasons = []
        if right.source_time_ns == left.source_time_ns:
            reasons.append('duplicate_source_timestamp')
        elif right.source_time_ns < left.source_time_ns:
            reasons.append('backward_source_timestamp')
        if right.sim_time_ns == left.sim_time_ns:
            reasons.append('duplicate_target_timestamp')
        elif right.sim_time_ns < left.sim_time_ns:
            reasons.append('backward_target_timestamp')
        if reasons:
            runs.append((start, i))
            breaks.append(UnmappedInterval(
                i, i + 1, left.source_time_ns, right.source_time_ns,
                left.sim_time_ns, right.sim_time_ns, ','.join(reasons)))
            start = i + 1
    runs.append((start, len(anchors) - 1))

    valid_runs = [run for run in runs if run[1] > run[0]]
    segments = tuple(ClockSegment(index, first, last, tuple(anchors[first:last + 1]))
                     for index, (first, last) in enumerate(valid_runs))
    unmapped = tuple(first for first, last in runs if first == last)
    return Segmentation('segmented', segments, tuple(breaks), unmapped)


def estimate_mapping(source_clock, target_clock, anchors, *, residual_threshold_ns):
    """Fit an affine map using explicit pairs; never use arrival timestamps.

    Pairwise median slope/intercept identify candidate outliers. The retained
    pairs are refit by ordinary least squares. The uncertainty is a conditional
    bound, not a confidence interval: max retained anchor bound plus max retained
    absolute residual. The caller chooses and justifies the residual threshold.
    """
    def unavailable(reason):
        return ClockMappingEstimate('unsupported', source_clock, target_clock, reason=reason)

    if (not isinstance(source_clock, str) or not source_clock or
            not isinstance(target_clock, str) or not target_clock or source_clock == target_clock):
        return unavailable('invalid or identical clock domains')
    if type(residual_threshold_ns) is not int or residual_threshold_ns < 0:
        return unavailable('invalid residual threshold')
    if not isinstance(anchors, (list, tuple)) or len(anchors) < 3:
        return unavailable('at least three explicit pairs required to assess residuals')
    if any(not isinstance(a, ClockAnchor) or any(type(v) is not int or v < 0 for v in
           (a.source_time_ns, a.sim_time_ns, a.uncertainty_ns)) for a in anchors):
        return unavailable('invalid anchor')
    if len({a.source_time_ns for a in anchors}) < 3:
        return unavailable('at least three distinct source timestamps required')

    # Work relative to the first pair to avoid precision loss at large epoch values.
    x0, y0 = anchors[0].source_time_ns, anchors[0].sim_time_ns
    xs = [a.source_time_ns - x0 for a in anchors]
    ys = [a.sim_time_ns - y0 for a in anchors]
    slopes = sorted((ys[j] - ys[i]) / (xs[j] - xs[i])
                    for i in range(len(xs)) for j in range(i + 1, len(xs)) if xs[j] != xs[i])
    robust_slope = slopes[len(slopes) // 2]
    intercepts = sorted(y - robust_slope * x for x, y in zip(xs, ys))
    robust_intercept = intercepts[len(intercepts) // 2]
    candidate_residuals = [y - (robust_intercept + robust_slope * x) for x, y in zip(xs, ys)]
    retained = [i for i, residual in enumerate(candidate_residuals)
                if abs(residual) <= residual_threshold_ns]
    if len(retained) < 3:
        return unavailable('fewer than three pairs remain within residual threshold')

    mean_x = sum(xs[i] for i in retained) / len(retained)
    mean_y = sum(ys[i] for i in retained) / len(retained)
    denom = sum((xs[i] - mean_x) ** 2 for i in retained)
    if denom == 0:
        return unavailable('retained source timestamps do not span time')
    slope = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in retained) / denom
    intercept = mean_y - slope * mean_x
    target_origin = round(y0 + intercept)
    target_origin_offset = target_origin - y0
    residuals = tuple(round((a.sim_time_ns - y0) -
                            (target_origin_offset + slope * (a.source_time_ns - x0)))
                      for a in anchors)
    outliers = tuple(i for i in range(len(anchors)) if i not in retained)
    residual_bound = max(abs(residuals[i]) for i in retained)
    uncertainty = max(anchors[i].uncertainty_ns for i in retained) + residual_bound
    return ClockMappingEstimate(
        'estimated', source_clock, target_clock, x0, target_origin, slope,
        residuals, outliers, uncertainty)


def align(source_clock, source_time_ns, arrival_utc, anchors, *, model_uncertainty_ns):
    """Interpolate between paired anchors; never infer a mapping from arrivals.

    Uncertainty is conditional on the caller's anchor and interpolation error bounds.
    """
    def unavailable(reason):
        return Alignment('unsupported', source_clock, source_time_ns, arrival_utc, reason=reason)

    if not isinstance(source_clock, str) or not source_clock or type(source_time_ns) is not int or source_time_ns < 0:
        return unavailable('invalid source clock or timestamp')
    if not isinstance(arrival_utc, str) or not arrival_utc:
        return unavailable('missing arrival timestamp')
    if type(model_uncertainty_ns) is not int or model_uncertainty_ns < 0:
        return unavailable('invalid model uncertainty')
    if not isinstance(anchors, (list, tuple)) or len(anchors) < 2:
        return unavailable('at least two paired anchors required')
    if any(not isinstance(a, ClockAnchor) or any(type(v) is not int or v < 0 for v in
           (a.source_time_ns, a.sim_time_ns, a.uncertainty_ns)) for a in anchors):
        return unavailable('invalid anchor')
    if any(b.source_time_ns <= a.source_time_ns or b.sim_time_ns <= a.sim_time_ns
           for a, b in zip(anchors, anchors[1:])):
        return unavailable('clock reset, wrap, pause, or unordered anchors')
    for a, b in zip(anchors, anchors[1:]):
        if a.source_time_ns <= source_time_ns <= b.source_time_ns:
            fraction = Fraction(source_time_ns - a.source_time_ns, b.source_time_ns - a.source_time_ns)
            estimate = a.sim_time_ns + fraction * (b.sim_time_ns - a.sim_time_ns)
            rounded = round(estimate)
            uncertainty = ((1 - fraction) * a.uncertainty_ns + fraction * b.uncertainty_ns
                           + model_uncertainty_ns + abs(estimate - rounded))
            ceiling = -(-uncertainty.numerator // uncertainty.denominator)
            return Alignment('aligned', source_clock, source_time_ns, arrival_utc, rounded, ceiling)
    return unavailable('outside paired anchor interval')
