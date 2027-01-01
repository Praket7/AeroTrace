"""Sampled mission outcome rules; timestamps are integer nanoseconds in one clock."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Outcome:
    status: str
    reason: str | None
    elapsed_ns: int
    dwell_ns: int


def _ns(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')


class MissionOutcome:
    """Evaluate ordered scalar position-error samples against configured limits."""

    def __init__(self, *, start_ns, tolerance_m, dwell_ns, timeout_ns, max_gap_ns):
        _ns(start_ns, 'start_ns')
        _ns(dwell_ns, 'dwell_ns')
        _ns(timeout_ns, 'timeout_ns', 1)
        _ns(max_gap_ns, 'max_gap_ns', 1)
        if (isinstance(tolerance_m, bool) or not isinstance(tolerance_m, (int, float))
                or not isfinite(tolerance_m) or tolerance_m < 0):
            raise ValueError('tolerance_m must be finite and nonnegative')
        self.start_ns, self.tolerance_m = start_ns, tolerance_m
        self.required_dwell_ns, self.timeout_ns, self.max_gap_ns = dwell_ns, timeout_ns, max_gap_ns
        self._last_ns = None
        self._hold_start_ns = None
        self._outcome = Outcome('running', None, 0, 0)

    @property
    def outcome(self):
        return self._outcome

    def update(self, timestamp_ns, error_m):
        """A missing error is None; it breaks the dwell interval."""
        self._validate_time(timestamp_ns)
        if error_m is not None and (isinstance(error_m, bool) or not isinstance(error_m, (int, float))
                                    or not isfinite(error_m) or error_m < 0):
            raise ValueError('error_m must be None or finite and nonnegative')
        elapsed = timestamp_ns - self.start_ns
        if elapsed >= self.timeout_ns:
            return self._finish('failure', 'timeout', self.timeout_ns, 0)
        if self._last_ns is not None and timestamp_ns - self._last_ns > self.max_gap_ns:
            self._hold_start_ns = None
        self._last_ns = timestamp_ns
        if error_m is None or error_m > self.tolerance_m:
            self._hold_start_ns = None
        elif self._hold_start_ns is None:
            self._hold_start_ns = timestamp_ns
        dwell = 0 if self._hold_start_ns is None else timestamp_ns - self._hold_start_ns
        if self._hold_start_ns is not None and dwell >= self.required_dwell_ns:
            return self._finish('success', None, elapsed, dwell)
        self._outcome = Outcome('running', None, elapsed, dwell)
        return self._outcome

    def fail(self, timestamp_ns, reason):
        """Record a caller-detected failure; deadline takes precedence."""
        self._validate_time(timestamp_ns)
        if not isinstance(reason, str) or not reason.strip() or reason == 'timeout':
            raise ValueError('reason must be a nonempty non-timeout string')
        elapsed = timestamp_ns - self.start_ns
        if elapsed >= self.timeout_ns:
            return self._finish('failure', 'timeout', self.timeout_ns, 0)
        return self._finish('failure', reason, elapsed, 0)

    def _validate_time(self, timestamp_ns):
        if self._outcome.status != 'running':
            raise ValueError('outcome is terminal')
        _ns(timestamp_ns, 'timestamp_ns')
        if timestamp_ns < self.start_ns or (self._last_ns is not None and timestamp_ns <= self._last_ns):
            raise ValueError('timestamps must be strictly increasing and at or after start')

    def _finish(self, status, reason, elapsed, dwell):
        self._outcome = Outcome(status, reason, elapsed, dwell)
        return self._outcome
