"""SITL-scoped, timestamp-checked adapter from camera frames to bounded proposals."""

from dataclasses import dataclass
import math

from .visual_correction import correction_from_detection
from .marker_detector import NoDetection, detect_marker


@dataclass(frozen=True)
class VisualCommand:
    """A bounded horizontal velocity proposal; this class sends no network data."""

    forward_m_s: float
    right_m_s: float
    status: str
    frame_stamp_ns: int | None


class SITLVisualController:
    """Convert fresh camera frames into bounded SITL-only correction proposals.

    ``now_ns`` and ``source_time_ns`` must share a monotonic simulation clock
    domain. Misses, stale frames and malformed images yield zero velocity.
    The caller remains responsible for setpoint scheduling and transport.
    """

    def __init__(self, *, mode, max_frame_age_ns=250_000_000,
                 gain_m_s_per_normalized_error=0.5, max_speed_m_s=0.5):
        if mode != 'sitl':
            raise ValueError("visual correction is restricted to mode='sitl'")
        if type(max_frame_age_ns) is not int or max_frame_age_ns <= 0:
            raise ValueError('max_frame_age_ns must be a positive integer')
        # Reuse the proposal validator for numeric configuration.
        correction_from_detection(NoDetection('configuration_check'), 2, 2,
                                  gain_m_s_per_normalized_error=gain_m_s_per_normalized_error,
                                  max_speed_m_s=max_speed_m_s)
        self.max_frame_age_ns = max_frame_age_ns
        self.gain_m_s_per_normalized_error = gain_m_s_per_normalized_error
        self.max_speed_m_s = max_speed_m_s

    @staticmethod
    def _stop(status, stamp):
        return VisualCommand(0.0, 0.0, status, stamp)

    def update(self, frame, *, now_ns):
        """Return a fresh bounded proposal or a zero-velocity fallback."""
        if type(now_ns) is not int or now_ns < 0:
            raise ValueError('now_ns must be a nonnegative integer')
        stamp = getattr(frame, 'source_time_ns', None)
        if type(stamp) is not int or stamp < 0 or stamp > now_ns:
            return self._stop('invalid_frame_time', stamp if type(stamp) is int else None)
        if now_ns - stamp > self.max_frame_age_ns:
            return self._stop('stale', stamp)
        try:
            detection = detect_marker(frame)
            proposal = correction_from_detection(
                detection, frame.width_px, frame.height_px,
                gain_m_s_per_normalized_error=self.gain_m_s_per_normalized_error,
                max_speed_m_s=self.max_speed_m_s)
        except (AttributeError, TypeError, ValueError, OverflowError):
            return self._stop('invalid_frame', stamp)
        if proposal.status == 'lost':
            return self._stop('lost', stamp)
        if not all(math.isfinite(v) for v in (proposal.forward_m_s, proposal.right_m_s)):
            return self._stop('invalid_proposal', stamp)
        return VisualCommand(proposal.forward_m_s, proposal.right_m_s, 'tracking', stamp)
