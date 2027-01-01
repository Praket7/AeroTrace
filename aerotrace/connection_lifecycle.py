"""Transport-independent connection and telemetry freshness tracking."""
from dataclasses import dataclass

from aerotrace.schema import _utc


@dataclass(frozen=True)
class ConnectionStatus:
    state: str
    state_since_utc: str
    observed_utc: str
    last_sample_utc: str | None
    sample_age_ns: int | None


class ConnectionLifecycle:
    """Track one connection; callers serialize events and provide both clocks."""

    def __init__(self, stale_after_ns, *, now_ns, now_utc):
        if type(stale_after_ns) is not int or stale_after_ns <= 0:
            raise ValueError('stale_after_ns must be a positive integer')
        self.stale_after_ns = stale_after_ns
        self._validate_time(now_ns, now_utc)
        self._last_now_ns = now_ns
        self._state = 'disconnected'
        self._since = now_utc
        self._sample_ns = None
        self._sample_utc = None

    @staticmethod
    def _validate_time(now_ns, now_utc):
        if type(now_ns) is not int or now_ns < 0:
            raise ValueError('now_ns must be a nonnegative integer')
        _utc(now_utc)

    def _observe(self, now_ns, now_utc):
        self._validate_time(now_ns, now_utc)
        if now_ns < self._last_now_ns:
            raise ValueError('monotonic time moved backwards')
        self._last_now_ns = now_ns

    def _transition(self, state, now_utc):
        if self._state != state:
            self._state, self._since = state, now_utc

    def connect(self, *, now_ns, now_utc):
        if self._state != 'disconnected':
            raise ValueError('connection is already active')
        self._observe(now_ns, now_utc)
        self._sample_ns = self._sample_utc = None
        self._transition('connecting', now_utc)
        return self.status(now_ns=now_ns, now_utc=now_utc)

    def sample(self, *, now_ns, now_utc):
        if self._state == 'disconnected':
            raise ValueError('sample received while disconnected')
        self._observe(now_ns, now_utc)
        self._sample_ns, self._sample_utc = now_ns, now_utc
        self._transition('live', now_utc)
        return self.status(now_ns=now_ns, now_utc=now_utc)

    def disconnect(self, *, now_ns, now_utc):
        self._observe(now_ns, now_utc)
        self._transition('disconnected', now_utc)
        return self.status(now_ns=now_ns, now_utc=now_utc)

    def status(self, *, now_ns, now_utc):
        self._observe(now_ns, now_utc)
        age = None if self._sample_ns is None else now_ns - self._sample_ns
        if self._state == 'live' and age >= self.stale_after_ns:
            self._transition('stale', now_utc)
        return ConnectionStatus(self._state, self._since, now_utc, self._sample_utc, age)
