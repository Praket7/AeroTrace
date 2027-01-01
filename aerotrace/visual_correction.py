"""Image-space classical baseline producing bounded simulated velocity proposals."""
from dataclasses import dataclass
import math

from .marker_detector import Detection, NoDetection, detect_marker


@dataclass(frozen=True)
class VisualSetpoint:
    forward_m_s: float
    right_m_s: float
    status: str  # 'tracking' or 'lost'


def visual_correction(frame, *, gain_m_s_per_normalized_error=0.5, max_speed_m_s=0.5):
    """Detect the marker and propose a body-horizontal velocity in m/s.

    Assumes a downward camera with image right = body right and image down =
    body forward. This is a simulation-only proposal, not a flight command.
    """
    for value in (gain_m_s_per_normalized_error, max_speed_m_s):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError('gain and speed limit must be finite and positive')
    detection = detect_marker(frame)
    return correction_from_detection(detection, frame.width_px, frame.height_px,
                                     gain_m_s_per_normalized_error=gain_m_s_per_normalized_error,
                                     max_speed_m_s=max_speed_m_s)


def correction_from_detection(detection, width_px, height_px, *, gain_m_s_per_normalized_error=0.5, max_speed_m_s=0.5):
    """Convert a valid detection to a speed-limited body-horizontal proposal."""
    for value in (gain_m_s_per_normalized_error, max_speed_m_s):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError('gain and speed limit must be finite and positive')
    if type(width_px) is not int or type(height_px) is not int or width_px < 2 or height_px < 2:
        raise ValueError('image dimensions must be integers of at least two pixels')
    if isinstance(detection, NoDetection):
        return VisualSetpoint(0.0, 0.0, 'lost')
    if not isinstance(detection, Detection) or not isinstance(detection.center_px, tuple) or len(detection.center_px) != 2:
        raise ValueError('invalid detection')
    u, v = detection.center_px
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (u, v)) or not (0 <= u < width_px and 0 <= v < height_px):
        raise ValueError('detection center must be finite and within the image')
    right = gain_m_s_per_normalized_error * ((u - (width_px - 1) / 2) / ((width_px - 1) / 2))
    forward = gain_m_s_per_normalized_error * ((v - (height_px - 1) / 2) / ((height_px - 1) / 2))
    speed = math.hypot(forward, right)
    if speed > max_speed_m_s:
        forward *= max_speed_m_s / speed
        right *= max_speed_m_s / speed
    return VisualSetpoint(forward, right, 'tracking')
