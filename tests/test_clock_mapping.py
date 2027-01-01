import unittest
from aerotrace.clock_mapping import ClockAnchor, align


class ClockMappingTests(unittest.TestCase):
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
