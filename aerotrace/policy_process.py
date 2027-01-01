"""Independently scheduled local policy calls with stale-result rejection."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import time

from aerotrace.policy_loader import run_plugin


class PolicyProcess:
    """Schedule one bounded trusted-policy subprocess at a time.

    This coordinates lifecycle only; the worker is not a security sandbox.
    """

    def __init__(self, path, manifest, limits_m_s, *, allowed_inputs,
                 timeout_s, cpu_seconds, max_output_bytes=65536, clock_ns=time.monotonic_ns):
        self._args = (path, deepcopy(manifest))
        self._limits = deepcopy(limits_m_s)
        self._kwargs = dict(allowed_inputs=tuple(allowed_inputs), timeout_s=timeout_s,
                            cpu_seconds=cpu_seconds, max_output_bytes=max_output_bytes)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='aerotrace-policy')
        self._next_id = 0
        self._pending = None
        self._stale = False
        self._closed = False
        self._state = 'idle'
        self._clock_ns = clock_ns
        self._timings = []
        self._measurement_overhead_ns = 0

    def _timestamp(self):
        before = time.perf_counter_ns()
        value = self._clock_ns()
        self._measurement_overhead_ns += time.perf_counter_ns() - before
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError('clock must return nonnegative monotonic integer nanoseconds')
        return value

    @staticmethod
    def _invoke(args, kwargs, request, limits, clock_ns):
        overhead_ns = 0
        before = time.perf_counter_ns()
        started_ns = clock_ns()
        overhead_ns += time.perf_counter_ns() - before
        try:
            result = run_plugin(*args, deepcopy(request), limits, **kwargs)
            error = None
        except Exception as exc:
            result, error = None, exc
        before = time.perf_counter_ns()
        finished_ns = clock_ns()
        overhead_ns += time.perf_counter_ns() - before
        return result, error, started_ns, finished_ns, overhead_ns

    def submit(self, request, *, scheduled_at_ns=None, deadline_ns=None):
        if self._closed:
            raise RuntimeError('policy process is closed')
        if self._pending is not None:
            raise RuntimeError('policy request already pending')
        submitted_ns = self._timestamp()
        if scheduled_at_ns is not None and (isinstance(scheduled_at_ns, bool) or not isinstance(scheduled_at_ns, int) or scheduled_at_ns < 0):
            raise ValueError('scheduled_at_ns must be nonnegative integer nanoseconds')
        if deadline_ns is not None and (isinstance(deadline_ns, bool) or not isinstance(deadline_ns, int) or deadline_ns < 0):
            raise ValueError('deadline_ns must be nonnegative integer nanoseconds')
        if scheduled_at_ns is not None and deadline_ns is not None and deadline_ns < scheduled_at_ns:
            raise ValueError('deadline_ns must not precede scheduled_at_ns')
        self._next_id += 1
        request_id = self._next_id
        future = self._executor.submit(self._invoke, self._args, self._kwargs, request,
                                       self._limits, self._clock_ns)
        self._pending = (request_id, future, scheduled_at_ns, deadline_ns, submitted_ns)
        self._stale = False
        self._state = 'running'
        return request_id

    def supersede(self):
        """Invalidate the current result. The bounded worker may finish later."""
        if self._pending is None:
            return None
        request_id = self._pending[0]
        self._stale = True
        self._state = 'recovering'
        # Cancellation can stop work that has not started. A running subprocess
        # is bounded by run_plugin's wall timeout and its eventual result is stale.
        self._pending[1].cancel()
        return request_id

    def poll(self):
        """Return (request_id, result, error), or None while pending/no result."""
        if self._pending is None:
            return None
        request_id, future, scheduled_at_ns, deadline_ns, submitted_ns = self._pending
        if not future.done():
            return None
        self._pending = None
        if self._stale:
            self._stale = False
            self._state = 'idle'
            return None
        try:
            result, error, started_ns, finished_ns, worker_overhead_ns = future.result()
            self._measurement_overhead_ns += worker_overhead_ns
            now_ns = self._timestamp()
            record = {
                'request_id': request_id,
                'scheduled_at_ns': scheduled_at_ns,
                'submitted_at_ns': submitted_ns,
                'started_at_ns': started_ns,
                'finished_at_ns': finished_ns,
                'scheduling_delay_ns': None if scheduled_at_ns is None else max(0, started_ns - scheduled_at_ns),
                'deadline_ns': deadline_ns,
                'deadline_missed': deadline_ns is not None and finished_ns > deadline_ns,
                'observed_at_ns': now_ns,
            }
            self._timings.append(record)
            self._state = 'recovering' if isinstance(error, TimeoutError) else 'idle'
            # Timeout/error responses carry no command; callers must submit a
            # fresh request before leaving recovery.
            return request_id, result, error
        except Exception as exc:
            self._state = 'recovering'
            return request_id, None, exc

    @property
    def busy(self):
        return self._pending is not None

    @property
    def state(self):
        """Lifecycle state: idle, running, or recovering after invalidation/failure."""
        return self._state

    @property
    def timing_records(self):
        return tuple(dict(record) for record in self._timings)

    @property
    def measurement_overhead_ns(self):
        return self._measurement_overhead_ns

    def close(self, *, wait=True):
        self._closed = True
        if self._pending is not None:
            self.supersede()
        self._executor.shutdown(wait=wait, cancel_futures=True)
