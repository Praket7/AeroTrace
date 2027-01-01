import unittest
from aerotrace.clock_mapping import ClockAnchor, align, estimate_mapping


class ClockMappingTests(unittest.TestCase):
    def test_affine_estimate_offset_and_drift_from_explicit_pairs(self):
        anchors = [ClockAnchor(x, 8_000 + round(x * 1.002), 4)
                   for x in (1_000_000, 2_000_000, 3_000_000, 4_000_000)]
        result = estimate_mapping('px4_boot', 'sim', anchors, residual_threshold_ns=10)
        self.assertEqual(result.status, 'estimated')
        self.assertEqual((result.source_origin_ns, result.target_origin_ns),
                         (1_000_000, 1_010_000))
        self.assertAlmostEqual(result.slope, 1.002)
        self.assertEqual(result.residuals_ns, (0, 0, 0, 0))
        self.assertEqual(result.outlier_indices, ())
        self.assertEqual(result.uncertainty_ns, 4)

    def test_outlier_is_reported_and_excluded_from_fit(self):
        anchors = [ClockAnchor(x, 5_000 + x + error, 3)
                   for x, error in ((0, 0), (1_000, 0), (2_000, 0), (3_000, 500), (4_000, 0))]
        result = estimate_mapping('source', 'target', anchors, residual_threshold_ns=20)
        self.assertEqual(result.status, 'estimated')
        self.assertEqual(result.outlier_indices, (3,))
        self.assertAlmostEqual(result.slope, 1)
        self.assertEqual(result.residuals_ns[3], 500)
        self.assertEqual(result.uncertainty_ns, 3)

    def test_insufficient_pairs_and_same_clock_are_refused(self):
        for source, target, anchors in (
                ('source', 'target', [ClockAnchor(0, 10, 1), ClockAnchor(1, 11, 1)]),
                ('source', 'target', [ClockAnchor(0, 10, 1), ClockAnchor(0, 11, 1), ClockAnchor(0, 12, 1)]),
                ('source', 'source', [ClockAnchor(0, 10, 1), ClockAnchor(1, 11, 1), ClockAnchor(2, 12, 1)])):
            with self.subTest(source=source, target=target):
                result = estimate_mapping(source, target, anchors, residual_threshold_ns=5)
                self.assertEqual(result.status, 'unsupported')
                self.assertIsNone(result.slope)

    def test_stream_records_are_not_an_estimator_input(self):
        # The estimator only accepts explicit ClockAnchor pairs; parallel streams
        # or arrival timestamps have no code path into this API.
        result = estimate_mapping('camera', 'sim', [0, 1, 2], residual_threshold_ns=5)
        self.assertEqual(result.status, 'unsupported')

    def test_synthetic_drift_and_uncertainty(self):
        # Source advances 1.001 seconds per simulation second.
        anchors = [ClockAnchor(0, 100, 10), ClockAnchor(1_001_000_000, 1_000_000_100, 30)]
        result = align('synthetic_boot', 500_500_000, '2027-01-01T00:00:01Z', anchors, model_uncertainty_ns=5)
        self.assertEqual((result.sim_time_ns, result.alignment_uncertainty_ns), (500_000_100, 25))
        self.assertEqual((result.source_time_ns, result.arrival_utc), (500_500_000, '2027-01-01T00:00:01Z'))

    def test_rounding_included_in_uncertainty(self):
        result = align('source', 1, 'arrival', [ClockAnchor(0, 0, 0), ClockAnchor(3, 2, 0)], model_uncertainty_ns=0)
        self.assertEqual((result.sim_time_ns, result.alignment_uncertainty_ns), (1, 1))

    def test_unsupported_cases(self):
        valid = [ClockAnchor(1, 1, 0), ClockAnchor(3, 3, 0)]
        for stamp, anchors, error in [(0, valid, 0), (4, valid, 0), (2, [], 0),
                (2, [ClockAnchor(1, 1, 0), ClockAnchor(1, 2, 0)], 0),
                (2, [ClockAnchor(1, 2, 0), ClockAnchor(3, 1, 0)], 0),
                (2, valid, -1)]:
            with self.subTest(stamp=stamp, anchors=anchors, error=error):
                result = align('source', stamp, 'arrival', anchors, model_uncertainty_ns=error)
                self.assertEqual(result.status, 'unsupported')
                self.assertIsNone(result.sim_time_ns)
                self.assertIsNone(result.alignment_uncertainty_ns)
