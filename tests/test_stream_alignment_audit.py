import unittest

from aerotrace.stream_alignment_audit import audit_stream_alignment


class StreamAlignmentAuditTests(unittest.TestCase):
    def test_explicit_paired_fixture_reports_coverage_skew_and_gaps(self):
        result = audit_stream_alignment({
            'camera': [0, 10, 20, 40],
            'action': [2, 12, 32, 42],
            'pose': [1, 11, 21, 31, 41],
        }, max_skew_ns=3, expected_period_ns={'camera': 10, 'action': 10, 'pose': 10})
        self.assertEqual(result['streams']['camera']['sample_count'], 4)
        self.assertEqual(result['streams']['camera']['gap_count'], 1)
        self.assertEqual(result['streams']['camera']['estimated_missing_periods'], 1)
        self.assertEqual(result['streams']['camera']['nearest_peer_skew']['action']['samples_with_peer'], 3)
        self.assertEqual(result['streams']['action']['nearest_peer_skew']['camera']['nearest_skew_max_ns'], 8)
        self.assertAlmostEqual(result['streams']['pose']['union_window_coverage_fraction'], 40 / 42)

    def test_real_log_shaped_missing_camera_is_explicit(self):
        result = audit_stream_alignment({'camera': [], 'action': [100, 200], 'pose': [110, 210]}, max_skew_ns=20)
        self.assertEqual(result['streams']['camera']['sample_count'], 0)
        self.assertIsNone(result['streams']['camera']['nearest_peer_skew']['pose']['nearest_skew_max_ns'])
        self.assertEqual(result['streams']['action']['nearest_peer_skew']['pose']['samples_with_peer'], 2)

    def test_rejects_unordered_and_invalid_inputs(self):
        for streams in ({'camera': [2, 1]}, {'camera': [1, 1]}, {'camera': [True]}):
            with self.subTest(streams=streams), self.assertRaises(ValueError):
                audit_stream_alignment(streams, max_skew_ns=1)
        with self.assertRaises(ValueError):
            audit_stream_alignment({'camera': [1]}, max_skew_ns=-1)

    def test_all_empty_streams_remain_unavailable(self):
        result = audit_stream_alignment({'camera': [], 'action': [], 'pose': []}, max_skew_ns=5)
        self.assertIsNone(result['union_start_ns'])
        self.assertIsNone(result['union_end_ns'])
        self.assertEqual(result['streams']['pose']['union_window_coverage_fraction'], 0.0)


if __name__ == '__main__':
    unittest.main()
