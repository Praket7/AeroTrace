"""Residuals for explicitly corresponding observed and predicted image corners."""
import math


def reprojection_residuals(predicted_px, observed_px, *, tolerance_px):
    """Return observed-minus-predicted residuals and Euclidean error in pixels.

    Correspondences must be supplied in the same order. The tolerance applies to
    each corner's Euclidean residual, not to an aggregate average.
    """
    try:
        tolerance = float(tolerance_px)
        predicted = list(predicted_px)
        observed = list(observed_px)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('invalid residual inputs') from exc
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('tolerance must be finite and nonnegative')
    if not predicted or len(predicted) != len(observed):
        raise ValueError('corner lists must be nonempty and have equal length')

    def pixel(value):
        try:
            xy = tuple(float(x) for x in value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError('corner must be a finite 2-vector') from exc
        if len(xy) != 2 or not all(math.isfinite(x) for x in xy):
            raise ValueError('corner must be a finite 2-vector')
        return xy

    corners = []
    for prediction, observation in zip(predicted, observed):
        u, v = pixel(prediction)
        observed_u, observed_v = pixel(observation)
        du, dv = observed_u - u, observed_v - v
        error = math.hypot(du, dv)
        if not math.isfinite(error):
            raise ValueError('residual must be finite')
        corners.append({'du_px': du, 'dv_px': dv, 'error_px': error})
    errors = [c['error_px'] for c in corners]
    return {'corners': corners, 'max_error_px': max(errors),
            'rms_error_px': math.hypot(*errors) / math.sqrt(len(errors)),
            'tolerance_px': tolerance, 'passed': all(e <= tolerance for e in errors)}
