"""Bounded reordering for a single timestamped stream and clock segment."""
import heapq


class ReorderBuffer:
    """Keep at most capacity samples, ordered by unique integer timestamps.

    push returns emitted samples; flush drains the remaining samples. The caller
    supplies a timestamp in one consistent clock domain and keeps stream identity.
    """

    def __init__(self, capacity):
        if type(capacity) is not int or capacity < 0:
            raise ValueError('capacity must be a nonnegative integer')
        self.capacity = capacity
        self._heap = []
        self._timestamps = set()
        self._frontier = None
        self.duplicates = 0
        self.late = 0

    @property
    def buffered(self):
        return len(self._heap)

    def push(self, timestamp, sample):
        if type(timestamp) is not int or timestamp < 0:
            raise ValueError('timestamp must be a nonnegative integer')
        if timestamp in self._timestamps or timestamp == self._frontier:
            self.duplicates += 1
            return []
        if self._frontier is not None and timestamp < self._frontier:
            self.late += 1
            return []
        heapq.heappush(self._heap, (timestamp, sample))
        self._timestamps.add(timestamp)
        return [self._emit()] if len(self._heap) > self.capacity else []

    def _emit(self):
        timestamp, sample = heapq.heappop(self._heap)
        self._timestamps.remove(timestamp)
        self._frontier = timestamp
        return sample

    def flush(self):
        return [self._emit() for _ in range(len(self._heap))]
