import json
import unittest

from aerotrace.alignment_report import (
    AlignmentReportError, export_alignment_report, import_alignment_report,
)
from aerotrace.clock_mapping import ClockAnchor, estimate_mapping
from aerotrace.frame_transform import FrameTransform


class AlignmentReportTests(unittest.TestCase):
    def setUp(self):
        self.anchors = [ClockAnchor(100, 1000, 2), ClockAnchor(200, 1101, 3),
                        ClockAnchor(300, 1200, 2), ClockAnchor(400, 1301, 4)]
        self.estimate = estimate_mapping("camera", "sim", self.anchors,
                                         residual_threshold_ns=10)
        self.transform = FrameTransform(
            "local_ned", "world_enu", "ekf-origin-1", "site-origin-1",
            ((0, 1, 0), (1, 0, 0), (0, 0, -1)), (2.0, 3.0, 0.5))
        self.report = export_alignment_report(
            self.estimate, self.anchors, self.transform,
            transform_provenance={"method": "surveyed fixture", "source": "operator supplied"})

    def test_json_round_trip_preserves_provenance_windows_and_residuals(self):
        restored = import_alignment_report(json.loads(json.dumps(self.report)),
                                           expected_source_clock="camera",
                                           expected_target_clock="sim",
                                           expected_source_frame="local_ned",
                                           expected_target_frame="world_enu",
                                           expected_source_origin="ekf-origin-1",
                                           expected_target_origin="site-origin-1")
        self.assertEqual(restored, self.report)
        self.assertEqual(restored["clock_mapping"]["validity"]["source_start_ns"], 100)
        self.assertEqual(restored["clock_mapping"]["validity"]["source_end_ns"], 400)
        self.assertEqual(restored["clock_mapping"]["residuals_ns"], list(self.estimate.residuals_ns))
        self.assertEqual(restored["frame_transform"]["transform_provenance"]["method"],
                         "surveyed fixture")

    def test_rejects_incompatible_clock_or_frame_mapping(self):
        for kwargs in ({"expected_source_clock": "ulog"},
                       {"expected_target_clock": "utc"},
                       {"expected_source_frame": "body_frd"},
                       {"expected_target_origin": "other-site"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(AlignmentReportError):
                import_alignment_report(self.report, **kwargs)

    def test_rejects_tampered_validity_and_unsupported_version(self):
        altered = json.loads(json.dumps(self.report))
        altered["clock_mapping"]["validity"]["source_end_ns"] += 1
        with self.assertRaises(AlignmentReportError):
            import_alignment_report(altered)
        altered = json.loads(json.dumps(self.report))
        altered["version"] = 2
        with self.assertRaises(AlignmentReportError):
            import_alignment_report(altered)

    def test_export_rejects_non_estimated_mapping(self):
        unsupported = estimate_mapping("a", "b", [], residual_threshold_ns=0)
        with self.assertRaises(AlignmentReportError):
            export_alignment_report(unsupported, self.anchors, self.transform,
                                    transform_provenance={"method": "fixture"})


if __name__ == "__main__":
    unittest.main()
