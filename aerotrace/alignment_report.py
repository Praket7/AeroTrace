"""Versioned JSON reports for clock and frame alignment provenance."""
import math

from aerotrace.clock_mapping import ClockAnchor, ClockMappingEstimate
from aerotrace.frame_transform import FrameTransform

SCHEMA = "aerotrace.alignment-report"
VERSION = 1


class AlignmentReportError(ValueError):
    """An alignment report is malformed, unsupported, or incompatible."""


def export_alignment_report(estimate, anchors, transform, *, transform_provenance):
    """Build a JSON-serializable report from an estimated mapping and transform."""
    if not isinstance(estimate, ClockMappingEstimate) or estimate.status != "estimated":
        raise AlignmentReportError("an estimated clock mapping is required")
    if (not isinstance(anchors, (list, tuple)) or len(anchors) < 3 or
            any(not isinstance(a, ClockAnchor) for a in anchors)):
        raise AlignmentReportError("at least three explicit clock anchors are required")
    if (any(type(v) is not int or v < 0 for a in anchors
            for v in (a.source_time_ns, a.sim_time_ns, a.uncertainty_ns)) or
            any(b.source_time_ns <= a.source_time_ns or b.sim_time_ns <= a.sim_time_ns
                for a, b in zip(anchors, anchors[1:]))):
        raise AlignmentReportError("anchors must be valid and strictly increasing")
    if len(estimate.residuals_ns) != len(anchors):
        raise AlignmentReportError("residual count must match anchor count")
    if not isinstance(transform, FrameTransform):
        raise AlignmentReportError("a validated FrameTransform is required")
    if not isinstance(transform_provenance, dict) or not transform_provenance:
        raise AlignmentReportError("transform provenance must be a nonempty object")
    if any(not isinstance(k, str) or not isinstance(v, (str, int, float, bool, type(None)))
           for k, v in transform_provenance.items()):
        raise AlignmentReportError("transform provenance values must be scalar")
    if (not math.isfinite(estimate.slope) or estimate.slope <= 0 or
            type(estimate.source_origin_ns) is not int or
            type(estimate.target_origin_ns) is not int or
            type(estimate.uncertainty_ns) is not int or estimate.uncertainty_ns < 0):
        raise AlignmentReportError("estimated mapping parameters are invalid")
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "clock_mapping": {
            "source_clock": estimate.source_clock,
            "target_clock": estimate.target_clock,
            "source_unit": "ns",
            "target_unit": "ns",
            "model": "affine",
            "source_origin_ns": estimate.source_origin_ns,
            "target_origin_ns": estimate.target_origin_ns,
            "slope": estimate.slope,
            "validity": {
                "source_start_ns": anchors[0].source_time_ns,
                "source_end_ns": anchors[-1].source_time_ns,
                "target_start_ns": anchors[0].sim_time_ns,
                "target_end_ns": anchors[-1].sim_time_ns,
                "extrapolation": "forbidden",
            },
            "uncertainty_bound_ns": estimate.uncertainty_ns,
            "residuals_ns": list(estimate.residuals_ns),
            "outlier_indices": list(estimate.outlier_indices),
            "anchors": [
                {"source_time_ns": a.source_time_ns, "target_time_ns": a.sim_time_ns,
                 "uncertainty_ns": a.uncertainty_ns}
                for a in anchors
            ],
        },
        "frame_transform": {
            "source_frame": transform.source_frame,
            "target_frame": transform.target_frame,
            "source_origin": transform.source_origin,
            "target_origin": transform.target_origin,
            "source_handedness": transform.source_handedness,
            "target_handedness": transform.target_handedness,
            "rotation": [list(row) for row in transform.rotation],
            "translation_m": list(transform.translation_m),
            "transform_provenance": dict(transform_provenance),
        },
    }


def import_alignment_report(report, *, expected_source_clock=None, expected_target_clock=None,
                            expected_source_frame=None, expected_target_frame=None,
                            expected_source_origin=None, expected_target_origin=None):
    """Validate a report and return its normalized JSON-safe representation."""
    if not isinstance(report, dict) or set(report) != {"schema", "version", "clock_mapping", "frame_transform"}:
        raise AlignmentReportError("report fields do not match version 1 schema")
    if report["schema"] != SCHEMA or type(report["version"]) is not int or report["version"] != VERSION:
        raise AlignmentReportError("unsupported alignment report schema or version")
    clock = report["clock_mapping"]
    frame = report["frame_transform"]
    clock_fields = {"source_clock", "target_clock", "source_unit", "target_unit", "model",
                    "source_origin_ns", "target_origin_ns", "slope", "validity",
                    "uncertainty_bound_ns", "residuals_ns", "outlier_indices", "anchors"}
    frame_fields = {"source_frame", "target_frame", "source_origin", "target_origin",
                    "source_handedness", "target_handedness", "rotation", "translation_m",
                    "transform_provenance"}
    if not isinstance(clock, dict) or set(clock) != clock_fields or not isinstance(frame, dict) or set(frame) != frame_fields:
        raise AlignmentReportError("mapping or transform fields do not match version 1 schema")
    for key, expected in (("source_clock", expected_source_clock), ("target_clock", expected_target_clock)):
        if expected is not None and clock.get(key) != expected:
            raise AlignmentReportError(f"incompatible {key}")
    for key, expected in (("source_frame", expected_source_frame), ("target_frame", expected_target_frame),
                          ("source_origin", expected_source_origin), ("target_origin", expected_target_origin)):
        if expected is not None and frame.get(key) != expected:
            raise AlignmentReportError(f"incompatible {key}")
    if clock["source_unit"] != "ns" or clock["target_unit"] != "ns" or clock["model"] != "affine":
        raise AlignmentReportError("unsupported clock units or mapping model")
    anchors = clock["anchors"]
    if not isinstance(anchors, list) or len(anchors) < 3:
        raise AlignmentReportError("at least three anchors are required")
    try:
        parsed = [ClockAnchor(a["source_time_ns"], a["target_time_ns"], a["uncertainty_ns"])
                  for a in anchors if isinstance(a, dict) and set(a) ==
                  {"source_time_ns", "target_time_ns", "uncertainty_ns"}]
        if len(parsed) != len(anchors):
            raise ValueError
        transform = FrameTransform(frame["source_frame"], frame["target_frame"],
                                   frame["source_origin"], frame["target_origin"],
                                   frame["rotation"], frame["translation_m"],
                                   frame["source_handedness"], frame["target_handedness"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AlignmentReportError("invalid anchors or frame transform") from exc
    if any(type(v) is not int or v < 0 for a in parsed
           for v in (a.source_time_ns, a.sim_time_ns, a.uncertainty_ns)) or any(
            b.source_time_ns <= a.source_time_ns or b.sim_time_ns <= a.sim_time_ns
            for a, b in zip(parsed, parsed[1:])):
        raise AlignmentReportError("anchors must be valid and strictly increasing")
    validity = clock["validity"]
    if (not isinstance(validity, dict) or set(validity) !=
            {"source_start_ns", "source_end_ns", "target_start_ns", "target_end_ns", "extrapolation"} or
            validity != {"source_start_ns": parsed[0].source_time_ns,
                         "source_end_ns": parsed[-1].source_time_ns,
                         "target_start_ns": parsed[0].sim_time_ns,
                         "target_end_ns": parsed[-1].sim_time_ns,
                         "extrapolation": "forbidden"}):
        raise AlignmentReportError("validity window does not match anchor coverage")
    slope = clock["slope"]
    if (type(clock["source_origin_ns"]) is not int or type(clock["target_origin_ns"]) is not int or
            isinstance(slope, bool) or not isinstance(slope, (int, float)) or
            not math.isfinite(slope) or slope <= 0 or type(clock["uncertainty_bound_ns"]) is not int or
            clock["uncertainty_bound_ns"] < 0):
        raise AlignmentReportError("invalid affine mapping parameters")
    residuals = clock["residuals_ns"]
    outliers = clock["outlier_indices"]
    if (not isinstance(residuals, list) or len(residuals) != len(parsed) or
            any(type(v) is not int for v in residuals) or not isinstance(outliers, list) or
            any(type(i) is not int or i < 0 or i >= len(parsed) for i in outliers) or
            len(set(outliers)) != len(outliers)):
        raise AlignmentReportError("invalid residual or outlier inventory")
    if len(parsed) - len(outliers) < 3:
        raise AlignmentReportError("at least three inlier anchors are required by the fit")
    inliers = [i for i in range(len(parsed)) if i not in set(outliers)]
    # Reconstruct the ordinary least-squares refit used by estimate_mapping,
    # relative to the serialized source origin to retain integer precision.
    if clock["source_origin_ns"] != parsed[0].source_time_ns:
        raise AlignmentReportError("source origin does not match the estimator origin")
    y0 = parsed[0].sim_time_ns
    xs = [parsed[i].source_time_ns - clock["source_origin_ns"] for i in inliers]
    ys = [parsed[i].sim_time_ns - y0 for i in inliers]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        raise AlignmentReportError("inlier anchors do not span source time")
    fitted_slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator
    fitted_origin = round(y0 + mean_y - fitted_slope * mean_x)
    if not math.isclose(slope, fitted_slope, rel_tol=1e-12, abs_tol=1e-12) or clock["target_origin_ns"] != fitted_origin:
        raise AlignmentReportError("serialized affine fit contradicts its inlier anchors")
    target_origin_offset = fitted_origin - y0
    expected_residuals = [round((a.sim_time_ns - y0) - (target_origin_offset + slope *
                            (a.source_time_ns - clock["source_origin_ns"]))) for a in parsed]
    if residuals != expected_residuals:
        raise AlignmentReportError("serialized residuals contradict anchors and affine fit")
    expected_uncertainty = max(parsed[i].uncertainty_ns for i in inliers) + max(
        abs(expected_residuals[i]) for i in inliers)
    if clock["uncertainty_bound_ns"] != expected_uncertainty:
        raise AlignmentReportError("serialized uncertainty contradicts retained anchors")
    # Recreate estimate_mapping's median pairwise candidate fit. The report
    # does not retain the original integer cutoff, but its declared partition
    # must still be achievable by some cutoff under this candidate fit.
    candidate_slopes = sorted(
        (parsed[j].sim_time_ns - parsed[i].sim_time_ns) /
        (parsed[j].source_time_ns - parsed[i].source_time_ns)
        for i in range(len(parsed)) for j in range(i + 1, len(parsed)))
    robust_slope = candidate_slopes[len(candidate_slopes) // 2]
    candidate_x = [a.source_time_ns - parsed[0].source_time_ns for a in parsed]
    candidate_y = [a.sim_time_ns - parsed[0].sim_time_ns for a in parsed]
    candidate_intercepts = sorted(y - robust_slope * x
                                  for x, y in zip(candidate_x, candidate_y))
    robust_intercept = candidate_intercepts[len(candidate_intercepts) // 2]
    candidate_residuals = [abs(y - (robust_intercept + robust_slope * x))
                           for x, y in zip(candidate_x, candidate_y)]
    if outliers:
        largest_inlier_candidate = max(candidate_residuals[i] for i in inliers)
        smallest_outlier_candidate = min(candidate_residuals[i] for i in outliers)
        if largest_inlier_candidate > math.floor(smallest_outlier_candidate):
            raise AlignmentReportError("outlier inventory contradicts robust anchor residuals")
    if (frame["source_handedness"] != "right-handed" or frame["target_handedness"] != "right-handed" or
            not isinstance(frame["transform_provenance"], dict) or not frame["transform_provenance"] or
            any(not isinstance(k, str) or not isinstance(v, (str, int, float, bool, type(None))) or
                (isinstance(v, float) and not math.isfinite(v))
                for k, v in frame["transform_provenance"].items())):
        raise AlignmentReportError("invalid transform provenance")
    return report
