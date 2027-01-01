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
