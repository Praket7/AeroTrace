"""Bounded capture-time delay for one camera stream and clock segment."""
from dataclasses import dataclass

from aerotrace.frame_identity import CapturedFrame, FrameLineage


def _ns(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f'{name} must be a nonnegative integer number of nanoseconds')


@dataclass(frozen=True)
class DelayedDelivery:
    frame: object
    delivery_time_ns: int
    age_ns: int
    delay_ns: int

    @property
    def actual_delay_ns(self):
        """Measured delivery age; configured delay is only a minimum."""
        return self.age_ns


class DelayQueue:
    """Select the newest retained capture at least delay_ns old at invocation."""

    def __init__(self, delay_ns, capacity):
        _ns(delay_ns, 'delay_ns')
        if type(capacity) is not int or capacity < 1:
            raise ValueError('capacity must be a positive integer')
        self.delay_ns = delay_ns
        self.capacity = capacity
        self._frames = []
        self._last_delivery_time = None
        self._frontier = None
        self._stream = None
        self.evicted = 0
        self.rejected = 0

    @property
    def buffered(self):
        return len(self._frames)

    def push(self, frame):
        if isinstance(frame, CapturedFrame):
            frame = FrameLineage(frame, ())
        if not isinstance(frame, FrameLineage):
            raise ValueError('frame must have capture lineage')
        capture = frame.capture.frame
        timestamp = capture.source_time_ns
        _ns(timestamp, 'capture time')
        stream = (capture.topic, capture.source_clock)
        if self._stream is not None and stream != self._stream:
            raise ValueError('queue accepts one topic and clock domain')
        if ((self._frontier is not None and timestamp <= self._frontier)
                or any(item.capture.frame.source_time_ns == timestamp for item in self._frames)):
            self.rejected += 1
            return False
        self._stream = stream
        self._frames.append(frame)
        self._frames.sort(key=lambda item: item.capture.frame.source_time_ns)
        if len(self._frames) > self.capacity:
            self._frames.pop(0)
            self.evicted += 1
        return True

    def deliver(self, delivery_time_ns):
        _ns(delivery_time_ns, 'delivery time')
        if self._last_delivery_time is not None and delivery_time_ns < self._last_delivery_time:
            raise ValueError('delivery time cannot move backwards; create a new queue')
        self._last_delivery_time = delivery_time_ns
        cutoff = delivery_time_ns - self.delay_ns
        eligible = [i for i, frame in enumerate(self._frames)
                    if frame.capture.frame.source_time_ns <= cutoff]
        if not eligible:
            return None
        index = eligible[-1]
        self._frames = self._frames[index:]
        selected = self._frames[0]
        timestamp = selected.capture.frame.source_time_ns
        self._frontier = timestamp
        lineage = selected.transformed(f'delay {self.delay_ns} ns')
        return DelayedDelivery(lineage.deliver(), delivery_time_ns,
                               delivery_time_ns - timestamp, self.delay_ns)
