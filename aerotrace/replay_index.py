"""In-memory index of explicitly simulation-timed recorded samples."""
from bisect import bisect_left, bisect_right
from copy import deepcopy
from dataclasses import dataclass


@dataclass(frozen=True)
class IndexedSample:
    sim_time_ns: int
    stream: str
    payload: object


class ReplayIndex:
    """Index samples in time order; an optional cap retains the newest samples."""

    def __init__(self, samples, *, max_samples=None):
        if max_samples is not None and (type(max_samples) is not int or max_samples < 0):
            raise ValueError('max_samples must be a nonnegative integer or None')
        ordered = []
        for sample in samples:
            if not isinstance(sample, IndexedSample):
                raise ValueError('samples must be IndexedSample instances')
            if type(sample.sim_time_ns) is not int or sample.sim_time_ns < 0:
                raise ValueError('sim_time_ns must be a nonnegative integer')
            if not isinstance(sample.stream, str) or not sample.stream.strip():
                raise ValueError('stream must be a nonempty string')
            ordered.append(sample)
        ordered.sort(key=lambda sample: sample.sim_time_ns)
        if max_samples is not None:
            ordered = ordered[-max_samples:] if max_samples else []
        ordered = [deepcopy(sample) for sample in ordered]
        self._samples = ordered
        self._times = [sample.sim_time_ns for sample in ordered]
        self._streams = {}
        for sample in ordered:
            self._streams.setdefault(sample.stream, []).append(sample)
        self._stream_times = {stream: [s.sim_time_ns for s in values]
                              for stream, values in self._streams.items()}

    @staticmethod
    def _time(value):
        if type(value) is not int or value < 0:
            raise ValueError('time must be a nonnegative integer in nanoseconds')

    def between(self, start_ns, end_ns):
        """Return samples in the inclusive interval, in stable time order."""
        self._time(start_ns)
        self._time(end_ns)
        if start_ns > end_ns:
            raise ValueError('start must not exceed end')
        left = bisect_left(self._times, start_ns)
        right = bisect_right(self._times, end_ns)
        return deepcopy(self._samples[left:right])

    def ordered(self):
        """Return all samples in stable simulation-time order."""
        return deepcopy(self._samples)

    def seek(self, stream, time_ns, *, max_age_ns):
        """Return the latest timestamp's samples, or [] when absent or stale.

        Equal-time samples are returned in input order. No interpolation or
        extrapolation before the first sample is performed.
        """
        self._time(time_ns)
        self._time(max_age_ns)
        times = self._stream_times.get(stream, [])
        right = bisect_right(times, time_ns)
        if not right or time_ns - times[right - 1] > max_age_ns:
            return []
        left = bisect_left(times, times[right - 1])
        return deepcopy(self._streams[stream][left:right])
