"""Simulated deadline supervisor; no execution or vehicle transport."""
from copy import deepcopy

from aerotrace.policy_adapter import invoke


class SimulatedPolicySupervisor:
    """One outstanding request, driven by caller-supplied monotonic nanoseconds."""

    def __init__(self, manifest, limits_m_s, deadline_ns):
        if type(deadline_ns) is not int or deadline_ns <= 0:
            raise ValueError('deadline_ns must be a positive integer')
        self.manifest = deepcopy(manifest)
        self.limits = deepcopy(limits_m_s)
        self.deadline_ns = deadline_ns
        self._last_ns = -1
        self._next_id = 0
        self._pending = None
        self._fallback = True
        self._events = []
        self._output = {'x': 0, 'y': 0, 'z': 0}

    @property
    def output(self):
        return deepcopy(self._output)

    @property
    def events(self):
        return deepcopy(self._events)

    def _advance(self, now_ns):
        if type(now_ns) is not int or now_ns < 0 or now_ns < self._last_ns:
            raise ValueError('time must be nonnegative monotonic nanoseconds')
        self._last_ns = now_ns
        if self._pending and now_ns >= self._pending[2]:
            request_id, _, deadline = self._pending
            self._pending = None
            self._output = {'x': 0, 'y': 0, 'z': 0}
            self._fallback = True
            self._events.append({'type': 'policy_timeout', 'request_id': request_id,
                                 'time_ns': now_ns, 'deadline_ns': deadline})

    def tick(self, now_ns):
        self._advance(now_ns)
        return self.output

    def start(self, request, now_ns):
        self._advance(now_ns)
        if self._pending is not None:
            raise ValueError('request already pending')
        self._next_id += 1
        self._pending = (self._next_id, deepcopy(request), now_ns + self.deadline_ns)
        return self._next_id

    def complete(self, request_id, response, now_ns):
        self._advance(now_ns)
        if self._pending is None or type(request_id) is not int or request_id != self._pending[0]:
            return False
        _, request, _ = self._pending
        # Invalid responses do not recover or clear the pending deadline.
        validated = invoke(lambda _: response, self.manifest, request, self.limits)
        self._pending = None
        self._output = deepcopy(validated['velocity_ned_m_s'])
        if self._fallback:
            self._events.append({'type': 'policy_recovered', 'request_id': request_id,
                                 'time_ns': now_ns})
        self._fallback = False
        return True
