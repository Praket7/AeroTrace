"""Strict clock and frame calibration from native observations."""
import math


class PreparationError(ValueError):
    pass


def shared_gazebo_clock(data):
    """Validate camera acquisition stamps against observed samples of their declared shared clock."""
    if not isinstance(data, dict) or data.get('evidence_type') != 'native_owned_sitl_observation':
        raise PreparationError('evidence_type must identify an owned native SITL observation')
    domain = data.get('clock_domain')
    if domain != 'gazebo_sim_time_ns':
        raise PreparationError('camera and observed clock must use gazebo_sim_time_ns')
    if data.get('attitude_source') != 'PX4_ATTITUDE_QUATERNION':
        raise PreparationError('actual PX4 ATTITUDE_QUATERNION observations are required')
    samples = data.get('samples')
    bounds = data.get('clock_bounds')
    if not isinstance(samples, dict) or not isinstance(bounds, dict):
        raise PreparationError('native camera samples and observed clock bounds are required')
    clocks, cameras = samples.get('gazebo_clock'), samples.get('camera')
    if not isinstance(clocks, list) or len(clocks) < 2 or not isinstance(cameras, list) or len(cameras) < 5:
        raise PreparationError('at least two observed Gazebo clock samples and five camera stamps are required')
    times = []
    for row in clocks:
        if not isinstance(row, dict) or row.get('message_type') != 'gz.msgs.Clock' or type(row.get('sim_time_ns')) is not int or row['sim_time_ns'] < 0:
            raise PreparationError('invalid observed gz.msgs.Clock sample')
        times.append(row['sim_time_ns'])
    if any(b <= a for a, b in zip(times, times[1:])):
        raise PreparationError('observed Gazebo clock samples must be strictly monotonic')
    lo, hi = min(times), max(times)
    if (bounds.get('first_observed_sim_time_ns') != lo or bounds.get('last_observed_sim_time_ns') != hi or
            bounds.get('sample_count') != len(times) or bounds.get('clock_message_type') != 'gz.msgs.Clock' or
            bounds.get('clock_topic') is None):
        raise PreparationError('clock bounds contradict observed Gazebo clock samples')
    camera_times = []
    for row in cameras:
        if (not isinstance(row, dict) or row.get('message_type') != 'gz.msgs.Image' or
                row.get('source_clock') != domain or row.get('provenance') != 'gazebo_transport' or
                type(row.get('source_time_ns')) is not int or row['source_time_ns'] < 0):
            raise PreparationError('camera stamp provenance or clock domain is invalid')
        camera_times.append(row['source_time_ns'])
    if any(b <= a for a, b in zip(camera_times, camera_times[1:])):
        raise PreparationError('camera acquisition stamps must be strictly monotonic')
    retained = [t for t in camera_times if lo <= t <= hi]
    if len(retained) < 5:
        raise PreparationError('fewer than five camera stamps overlap observed Gazebo clock bounds')
    if data.get('clock_pairs') not in (None, []):
        raise PreparationError('shared-clock evidence cannot also claim independent clock pairs')
    return {'mapping': 'shared_clock_identity', 'source_clock': domain, 'offset_ns': 0,
            'slope': 1.0, 'uncertainty_ns': None, 'sample_count': len(retained),
            'camera_input_count': len(camera_times),
            'camera_excluded_before_clock_start_count': sum(t < lo for t in camera_times),
            'camera_excluded_after_clock_end_count': sum(t > hi for t in camera_times),
            'clock_sample_count': len(times), 'observed_bounds_ns': [lo, hi],
            'uncertainty_semantics': 'unquantified; identity follows the declared shared Gazebo simulation-clock convention; observed clock bounds establish coverage only and do not measure timestamp error'}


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


def paired_gazebo_clock(data):
    """Require auditable same-event evidence before fitting independent clock domains."""
    if (not isinstance(data, dict) or data.get('evidence_type') != 'native_owned_sitl_observation' or
            data.get('clock_domain') != 'gazebo_sim_time_ns' or
            data.get('attitude_source') != 'PX4_ATTITUDE_QUATERNION'):
        raise PreparationError('paired evidence must identify the native observation and Gazebo target domain')
    source = data.get('paired_source_clock')
    method = data.get('pairing_method')
    rows = data.get('clock_pairs')
    if not isinstance(source, str) or not source.strip() or source == 'gazebo_sim_time_ns':
        raise PreparationError('independent pairs require a distinct named source clock')
    if not isinstance(method, str) or not method.strip() or not isinstance(rows, list) or len(rows) < 5:
        raise PreparationError('independent pairs require a declared method and at least five paired observations')
    ids, uncertainty = set(), []
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get('pair_id'), str) or not row['pair_id'].strip() or
                not isinstance(row.get('provenance'), str) or not row['provenance'].strip() or
                row.get('source_clock') != source or row.get('target_clock') != 'gazebo_sim_time_ns' or
                type(row.get('uncertainty_ns')) is not int or row['uncertainty_ns'] <= 0):
            raise PreparationError('each independent pair requires event identity, matching clock domains, provenance, and positive uncertainty')
        ids.add(row['pair_id']); uncertainty.append(row['uncertainty_ns'])
    if len(ids) != len(rows):
        raise PreparationError('independent pair event identities must be unique')
    result = fit_clock(rows)
    result['uncertainty_ns'] += max(uncertainty)
    result['source_clock'] = source
    result['uncertainty_semantics'] = 'maximum declared paired-observation bound plus retained fit residual and representation floor; conditional on supplied pairing provenance and bounds'
    return result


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
    if not isinstance(clock_source, str) or not clock_source.strip() or not isinstance(clock, dict):
        raise PreparationError('a named clock and positive measured uncertainty are required')
    if clock.get('mapping') == 'shared_clock_identity':
        if clock.get('uncertainty_ns') is not None or clock.get('source_clock') != clock_source or clock.get('sample_count', 0) < 5:
            raise PreparationError('shared-clock identity requires matching domain, camera sample count, and unquantified uncertainty')
    elif type(clock.get('uncertainty_ns')) is not int or clock['uncertainty_ns'] <= 0:
        raise PreparationError('independent clock mapping requires positive measured uncertainty')
    return {'schema_version': 1,
            'clock': {**clock, 'mapping': clock.get('mapping', 'offset_ns'), 'source_clock': clock_source,
                      'offset_ns': clock['offset_ns'], 'slope': clock['slope'],
                      'uncertainty_ns': clock.get('uncertainty_ns'), 'sample_count': clock['sample_count']},
            'velocity_transform': {'source_frame': 'body_frd', 'target_frame': 'local_ned',
                'source_origin': body_origin, 'target_origin': ned_origin,
                'rotation': quaternion_rotation_wxyz(attitude_wxyz),
                'translation_m': list(position_ned_m)},
            'snapshot_limitations': 'single observed PX4 attitude and position; transform is not time invariant during vehicle rotation or translation'}
