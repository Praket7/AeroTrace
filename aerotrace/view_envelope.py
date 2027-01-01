"""Classify a camera view against a declared, synthetic-friendly envelope."""

import math


def _vector(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name} must contain three finite numbers")
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in value):
        raise ValueError(f"{name} must contain three finite numbers")
    return value


def _unit(value, name):
    v = _vector(value, name)
    length = math.hypot(*v)
    if not math.isfinite(length) or length == 0:
        raise ValueError(f"{name} must have finite nonzero length")
    return tuple(x / length for x in v)


def classify_view(envelope, *, frame, position_m, forward):
    """Return declared coverage status; invalid or mismatched input raises ValueError."""
    if not isinstance(envelope, dict) or type(envelope.get("version")) is not int or envelope.get("version") != 1:
        raise ValueError("unsupported envelope version")
    declared_frame = envelope.get("frame")
    if not isinstance(declared_frame, str) or not declared_frame.strip() or frame != declared_frame:
        raise ValueError("view and envelope frames must match")
    lower = _vector(envelope.get("min_position_m"), "min_position_m")
    upper = _vector(envelope.get("max_position_m"), "max_position_m")
    if any(a > b for a, b in zip(lower, upper)):
        raise ValueError("position bounds are reversed")
    axis = _unit(envelope.get("forward_axis"), "forward_axis")
    angle = envelope.get("max_angle_deg")
    if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not math.isfinite(angle) or not 0 <= angle <= 180:
        raise ValueError("max_angle_deg must be finite and between 0 and 180")
    position = _vector(position_m, "position_m")
    direction = _unit(forward, "forward")
    position_ok = all(a <= p <= b for a, p, b in zip(lower, position, upper))
    # atan2 remains stable at both 0 and 180 degrees.
    cross = (axis[1]*direction[2] - axis[2]*direction[1], axis[2]*direction[0] - axis[0]*direction[2], axis[0]*direction[1] - axis[1]*direction[0])
    separation = math.degrees(math.atan2(math.hypot(*cross), sum(a*b for a, b in zip(axis, direction))))
    direction_ok = separation <= angle
    return {"status": "inside_declared_envelope" if position_ok and direction_ok else "outside_declared_envelope", "position_inside": position_ok, "direction_inside": direction_ok}
