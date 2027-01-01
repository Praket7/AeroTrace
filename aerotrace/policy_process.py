"""Independently scheduled local policy calls with stale-result rejection."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

from aerotrace.policy_loader import run_plugin


class PolicyProcess:
    """Schedule one bounded trusted-policy subprocess at a time.

    This coordinates lifecycle only; the worker is not a security sandbox.
    """

    def __init__(self, path, manifest, limits_m_s, *, allowed_inputs,
                 timeout_s, cpu_seconds, max_output_bytes=65536):
        self._args = (path, deepcopy(manifest))
        self._limits = deepcopy(limits_m_s)
        self._kwargs = dict(allowed_inputs=tuple(allowed_inputs), timeout_s=timeout_s,
                            cpu_seconds=cpu_seconds, max_output_bytes=max_output_bytes)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='aerotrace-policy')
        self._next_id = 0
        self._pending = None
        self._stale = False
        self._closed = False

    def submit(self, request):
        if self._closed:
            raise RuntimeError('policy process is closed')
        if self._pending is not None:
            raise RuntimeError('policy request already pending')
        self._next_id += 1
        request_id = self._next_id
        future = self._executor.submit(run_plugin, *self._args, deepcopy(request), self._limits,
                                       **self._kwargs)
        self._pending = (request_id, future)
        self._stale = False
        return request_id

    def supersede(self):
        """Invalidate the current result. The bounded worker may finish later."""
        if self._pending is None:
            return None
        request_id, _ = self._pending
        self._stale = True
        return request_id

    def poll(self):
        """Return (request_id, result, error), or None while pending/no result."""
        if self._pending is None:
            return None
        request_id, future = self._pending
        if not future.done():
            return None
        self._pending = None
        if self._stale:
            self._stale = False
            return None
        try:
            return request_id, future.result(), None
        except Exception as exc:
            return request_id, None, exc

    @property
    def busy(self):
        return self._pending is not None

    def close(self, *, wait=True):
        self._closed = True
        if self._pending is not None:
            self.supersede()
        self._executor.shutdown(wait=wait, cancel_futures=True)
