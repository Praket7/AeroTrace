"""Distortion-free pinhole projection with explicit world-frame camera axes."""
import math


def _vector(value, name):
    try:
        result = tuple(float(x) for x in value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite 3-vector") from exc
    if len(result) != 3 or not all(math.isfinite(x) for x in result):
        raise ValueError(f"{name} must be a finite 3-vector")
    return result


def project_points(points_world_m, *, position_world_m, right_world, down_world,
                   forward_world, fx_px, fy_px, cx_px, cy_px):
    """Return (u, v) pixels for points in front of an ideal optical camera.

    The right/down/forward unit vectors are expressed in the same world frame as
    the points and camera position. Points outside the image are not clipped.
    """
    position = _vector(position_world_m, 'position')
    basis = [_vector(v, 'camera axis') for v in (right_world, down_world, forward_world)]
    dot = lambda a, b: sum(x*y for x, y in zip(a, b))
    for i, axis in enumerate(basis):
        for j, other in enumerate(basis):
            if not math.isclose(dot(axis, other), float(i == j), abs_tol=1e-7):
                raise ValueError('camera axes must be orthonormal')
    r, d, f = basis
    cross = (r[1]*d[2]-r[2]*d[1], r[2]*d[0]-r[0]*d[2], r[0]*d[1]-r[1]*d[0])
    if not all(math.isclose(a, b, abs_tol=1e-7) for a, b in zip(cross, f)):
        raise ValueError('camera axes must be right-handed')
    try:
        fx, fy, cx, cy = map(float, (fx_px, fy_px, cx_px, cy_px))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('intrinsics must be finite numbers') from exc
    if not all(math.isfinite(x) for x in (fx, fy, cx, cy)) or fx <= 0 or fy <= 0:
        raise ValueError('intrinsics must be finite, with positive focal lengths')
    result = []
    for point in points_world_m:
        p = _vector(point, 'point')
        delta = tuple(a-b for a, b in zip(p, position))
        depth = dot(delta, f)
        if not math.isfinite(depth) or depth <= 0:
            raise ValueError('point must have finite positive camera depth')
        u, v = fx * (dot(delta, r) / depth) + cx, fy * (dot(delta, d) / depth) + cy
        if not math.isfinite(u) or not math.isfinite(v):
            raise ValueError('projected coordinates must be finite')
        result.append((u, v))
    return result
