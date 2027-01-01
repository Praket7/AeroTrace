"""Bounded, best-effort frame delivery to independent subscribers."""
from dataclasses import dataclass
from queue import Full, Queue
from threading import Lock


@dataclass(frozen=True)
class QueueStats:
    offered: int
    enqueued: int
    dropped: int


class Subscriber:
    """A FIFO which drops new frames when full, retaining earlier frames."""

    def __init__(self, capacity):
        if type(capacity) is not int or capacity < 1:
            raise ValueError('capacity must be a positive integer')
        self._queue = Queue(maxsize=capacity)
        self._lock = Lock()
        self._offered = self._enqueued = self._dropped = 0

    def offer(self, frame):
        """Return immediately on a full queue; never wait for a consumer."""
        with self._lock:
            self._offered += 1
            try:
                self._queue.put_nowait(frame)
            except Full:
                self._dropped += 1
                return False
            self._enqueued += 1
            return True

    def receive_nowait(self):
        """Return the next frame, or raise queue.Empty."""
        return self._queue.get_nowait()

    def stats(self):
        with self._lock:
            return QueueStats(self._offered, self._enqueued, self._dropped)


class FrameFanout:
    """Publish frames to a fixed set of independently bounded subscribers."""

    def __init__(self, subscribers):
        self._subscribers = tuple(subscribers)
        if any(not isinstance(s, Subscriber) for s in self._subscribers):
            raise TypeError('subscribers must be Subscriber instances')
        if len({id(s) for s in self._subscribers}) != len(self._subscribers):
            raise ValueError('duplicate subscriber')

    def publish(self, frame):
        """Offer a frame to every subscriber; return number of dropped copies."""
        return sum(not subscriber.offer(frame) for subscriber in self._subscribers)
