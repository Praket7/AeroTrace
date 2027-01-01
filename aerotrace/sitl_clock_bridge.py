"""Capture explicit PX4-to-Gazebo clock pairs for the shared mapping contract.

This module does not infer simultaneity from packet arrival. A native adapter
must provide timestamps for the same identified event and an uncertainty bound.
"""

from dataclasses import dataclass

from aerotrace.clock_mapping import ClockAnchor, estimate_mapping, split_mapping_segments


@dataclass(frozen=True)
class SitlClockPair:
    event_id: str
    source_clock: str
    source_time_ns: int
    sim_time_ns: int
    uncertainty_ns: int
    method: str

    def anchor(self):
        if (not isinstance(self.event_id, str) or not self.event_id.strip()
                or not isinstance(self.source_clock, str) or not self.source_clock.strip()
                or not isinstance(self.method, str) or not self.method.strip()):
            raise ValueError('event_id, source_clock, and method are required')
        values = (self.source_time_ns, self.sim_time_ns, self.uncertainty_ns)
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError('clock values and uncertainty must be nonnegative integer nanoseconds')
        return ClockAnchor(self.source_time_ns, self.sim_time_ns, self.uncertainty_ns)


class SitlClockBridge:
    """Keep native clock pairs in input order and estimate only valid segments."""

    def __init__(self, source_clock='px4_boot_ns', target_clock='gazebo_sim_ns'):
        if (not isinstance(source_clock, str) or not source_clock.strip()
                or not isinstance(target_clock, str) or not target_clock.strip()
                or source_clock == target_clock):
            raise ValueError('distinct nonempty source and target clock names are required')
        self.source_clock = source_clock
        self.target_clock = target_clock
        self._pairs = []

    @property
    def pairs(self):
        return tuple(self._pairs)

    def capture(self, pair):
        """Capture a caller-paired observation; no receive time is accepted."""
        if not isinstance(pair, SitlClockPair):
            raise TypeError('pair must be a SitlClockPair')
        if pair.source_clock != self.source_clock:
            raise ValueError('pair source clock does not match bridge source clock')
        pair.anchor()  # validate before changing bridge state
        if self._pairs and pair.event_id == self._pairs[-1].event_id:
            raise ValueError('event_id must distinguish consecutive paired observations')
        self._pairs.append(pair)
        return pair

    def segments(self):
        return split_mapping_segments([pair.anchor() for pair in self._pairs])

    def estimate(self, *, residual_threshold_ns):
        """Estimate only when the capture stream is one strictly increasing run."""
        segmentation = self.segments()
        if len(segmentation.segments) != 1 or segmentation.unmapped_intervals or segmentation.unmapped_anchor_indices:
            return None
        return estimate_mapping(self.source_clock, self.target_clock,
                                [pair.anchor() for pair in self._pairs],
                                residual_threshold_ns=residual_threshold_ns)
