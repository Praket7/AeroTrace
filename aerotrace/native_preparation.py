"""Strict clock and frame calibration from native observations."""
import math


class PreparationError(ValueError):
    pass


def fit_clock(samples, *, max_residual_ns=20_000_000, max_rate_error_ppm=2000):
    """Fit source_ns -> Gazebo sim_time_ns; reject sparse/unstable domains.

    At least five ordered observations are required. Residual spread is a
    conservative uncertainty bound, not a claim of simultaneous acquisition.
    """
    if not isinstance(samples, list) or len(samples) < 5:
        raise PreparationError('clock alignment needs at least five paired observations')
    points = []
    for row in samples:
        if not isinstance(row, dict):
            raise PreparationError('clock observation must be an object')
        x, y = row.get('source_ns'), row.get('sim_time_ns')
        if type(x) is not int or type(y) is not int or x < 0 or y < 0:
            raise PreparationError('clock observations require nonnegative integer nanoseconds')
        points.append((x, y))
    if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(points, points[1:])):
        raise PreparationError('clock observations are repeated, reversed, or ambiguous')
    x0, y0 = points[0]
    xs, ys = [x-x0 for x, _ in points], [y-y0 for _, y in points]
    xbar, ybar = sum(xs)/len(xs), sum(ys)/len(ys)
    denom = sum((x-xbar)**2 for x in xs)
    if denom <= 0:
        raise PreparationError('clock source has no measurable progression')
    slope = sum((x-xbar)*(y-ybar) for x, y in zip(xs, ys))/denom
    if not math.isfinite(slope) or abs(slope-1)*1e6 > max_rate_error_ppm:
        raise PreparationError('clock rate is unstable or incompatible with monotonic time')
    intercept = ybar - slope*xbar
    residual = [abs(y - (slope*x+intercept)) for x, y in zip(xs, ys)]
    fit_residual = math.ceil(max(residual))
    if fit_residual > max_residual_ns:
        raise PreparationError(f'clock alignment residual {fit_residual} ns exceeds limit {max_residual_ns} ns')
    # One nanosecond is the representation floor, not the full acquisition
    # error budget. That budget must be supplied by the native recorder.
    uncertainty = fit_residual + 1
    offset = round(y0 + intercept - slope*x0)
    return {'slope': slope, 'offset_ns': offset, 'uncertainty_ns': uncertainty,
            'sample_count': len(points), 'max_residual_ns': fit_residual,
            'interpretation': 'source timestamp mapped to observed Gazebo simulation clock; samples must be paired at acquisition, not by arrival coincidence'}


def quaternion_rotation_wxyz(q):
    """Return local-NED-from-body-FRD rotation from measured PX4 attitude."""
    if not isinstance(q, (list, tuple)) or len(q) != 4 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in q):
        raise PreparationError('PX4 attitude quaternion must be four finite w,x,y,z values')
    norm = math.sqrt(sum(v*v for v in q))
    if abs(norm-1) > 1e-3:
        raise PreparationError('PX4 attitude quaternion is not unit length')
    w, x, y, z = (v/norm for v in q)
    return [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
            [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
            [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]


def calibration_snapshot(*, attitude_wxyz, position_ned_m, body_origin, ned_origin,
                         clock_source, clock):
    if not isinstance(body_origin, str) or not body_origin.strip() or not isinstance(ned_origin, str) or not ned_origin.strip():
        raise PreparationError('explicit body and local-NED origin definitions are required')
    if not isinstance(position_ned_m, (list, tuple)) or len(position_ned_m) != 3 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in position_ned_m):
        raise PreparationError('observed PX4 local-NED position must have three finite metre values')
    if not isinstance(clock_source, str) or not clock_source.strip() or clock['uncertainty_ns'] <= 0:
        raise PreparationError('a named clock and positive measured uncertainty are required')
    return {'schema_version': 1,
            'clock': {'mapping': 'offset_ns', 'source_clock': clock_source,
                      'offset_ns': clock['offset_ns'], 'slope': clock['slope'],
                      'uncertainty_ns': clock['uncertainty_ns'],
                      'sample_count': clock['sample_count']},
            'velocity_transform': {'source_frame': 'body_frd', 'target_frame': 'local_ned',
                'source_origin': body_origin, 'target_origin': ned_origin,
                'rotation': quaternion_rotation_wxyz(attitude_wxyz),
                'translation_m': list(position_ned_m)},
            'snapshot_limitations': 'single observed PX4 attitude and position; transform is not time invariant during vehicle rotation or translation'}
