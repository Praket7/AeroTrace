"""Explicit rigid transforms between right-handed local coordinate frames.

Coordinates and translations are in metres. A transform maps a point as
``p_target = R_target_from_source * p_source + t_target_from_source``.
"""
from dataclasses import dataclass
import math


Vector3 = tuple[float, float, float]
Matrix3 = tuple[tuple[float, float, float], ...]


def _vector(value, name):
    if (not isinstance(value, (tuple, list)) or len(value) != 3 or
            any(isinstance(x, bool) or not isinstance(x, (int, float)) or
                not math.isfinite(x) for x in value)):
        raise ValueError(f"{name} must contain three finite numbers")
    return tuple(float(x) for x in value)


def _matrix(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("rotation must be a 3 by 3 matrix")
    rows = tuple(_vector(row, "rotation row") for row in value)
    # A rotation must preserve lengths and angles and preserve handedness.
    for i in range(3):
        for j in range(3):
            dot = sum(rows[i][k] * rows[j][k] for k in range(3))
            if abs(dot - (1.0 if i == j else 0.0)) > 1e-9:
                raise ValueError("rotation must be orthonormal")
    det = (rows[0][0] * (rows[1][1] * rows[2][2] - rows[1][2] * rows[2][1])
           - rows[0][1] * (rows[1][0] * rows[2][2] - rows[1][2] * rows[2][0])
           + rows[0][2] * (rows[1][0] * rows[2][1] - rows[1][1] * rows[2][0]))
    if abs(det - 1.0) > 1e-9:
        raise ValueError("rotation must preserve right-handedness (determinant +1)")
    return rows


def _apply(rotation, vector):
    return tuple(sum(rotation[i][j] * vector[j] for j in range(3)) for i in range(3))


def _multiply(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
                 for i in range(3))


@dataclass(frozen=True)
class FrameTransform:
    """Rigid transform with named frame and origin endpoints.

    ``translation_m`` is the source origin's position relative to the target
    origin, expressed in target-frame axes. Both frames must be right-handed.
    """
    source_frame: str
    target_frame: str
    source_origin: str
    target_origin: str
    rotation: Matrix3
    translation_m: Vector3
    source_handedness: str = "right-handed"
    target_handedness: str = "right-handed"

    def __post_init__(self):
        for name in ("source_frame", "target_frame", "source_origin", "target_origin"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        for name in ("source_handedness", "target_handedness"):
            if getattr(self, name) != "right-handed":
                raise ValueError(f"{name} must be 'right-handed'; left-handed transforms are unsupported")
        object.__setattr__(self, "rotation", _matrix(self.rotation))
        object.__setattr__(self, "translation_m", _vector(self.translation_m, "translation_m"))

    def transform_point(self, point_m) -> Vector3:
        point = _vector(point_m, "point_m")
        rotated = _apply(self.rotation, point)
        return tuple(rotated[i] + self.translation_m[i] for i in range(3))

    def then(self, after: "FrameTransform") -> "FrameTransform":
        """Compose self (A→B) followed by after (B→C), yielding A→C."""
        if not isinstance(after, FrameTransform):
            raise ValueError("after must be a FrameTransform")
        if (self.target_frame, self.target_origin) != (after.source_frame, after.source_origin):
            raise ValueError("transform endpoints and origins do not compose")
        rotation = _multiply(after.rotation, self.rotation)
        moved_translation = _apply(after.rotation, self.translation_m)
        translation = tuple(moved_translation[i] + after.translation_m[i] for i in range(3))
        return FrameTransform(self.source_frame, after.target_frame,
                              self.source_origin, after.target_origin,
                              rotation, translation)


def ned_to_enu(origin_id: str) -> FrameTransform:
    """Convert local NED coordinates to ENU while retaining the same origin."""
    if not isinstance(origin_id, str) or not origin_id.strip():
        raise ValueError("origin_id must be a nonempty explicit origin identifier")
    # East=NED y, North=NED x, Up=-NED z. This is a proper 180-degree
    # rotation about the (1,1,0)/sqrt(2) axis, so both frames stay right-handed.
    return FrameTransform("local_ned", "world_enu", origin_id, origin_id,
                          ((0, 1, 0), (1, 0, 0), (0, 0, -1)), (0, 0, 0))


def world_enu_to_px4_local_ned(*, world_origin_id, px4_origin_id,
                               rotation_ned_from_enu, translation_ned_m):
    """Build explicit world ENU → PX4 local NED registration.

    Rotation and translation must come from a documented registration. The
    identity-orientation NED/ENU axis conversion is not a world-origin match.
    """
    return FrameTransform("world_enu", "local_ned", world_origin_id, px4_origin_id,
                          rotation_ned_from_enu, translation_ned_m)
