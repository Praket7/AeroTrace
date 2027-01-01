import json
import unittest

from aerotrace.reference_comparison import compare_log_segments


class ReferenceComparisonTests(unittest.TestCase):
    def setUp(self):
        self.first = {
            'segment_id': 'run-a:segment-2', 'source': 'fixture A',
            'frame': 'px4_local_ned', 'clock': 'px4_boot_clock_unaligned',
            'samples': [
                {'time_ns': 10, 'position_m': (0.0, None, 1.0)},
                {'time_ns': 20, 'position_m': (1.0, None, 1.5)},
                {'time_ns': 30, 'position_m': (2.0, None, 2.0)},
            ],
        }
        self.second = {
            'segment_id': 'run-b:segment-1', 'source': 'fixture B',
            'frame': 'px4_local_ned', 'clock': 'px4_boot_clock_unaligned',
            'samples': [
                {'time_ns': 100, 'position_m': (0.0, 4.0, 1.0)},
                {'time_ns': 110, 'position_m': (0.5, 4.5, 1.5)},
            ],
        }

    def test_report_is_reproducible_and_exposes_units_coverage_and_missing_data(self):
        report = compare_log_segments(self.first, self.second)
        self.assertEqual(report, compare_log_segments(self.first, self.second))
        self.assertEqual(report['comparison_basis']['position_unit'], 'm')
        self.assertEqual(report['comparison_basis']['time_unit'], 'ns')
        self.assertEqual(report['segments'][0]['axis_coverage']['east']['missing_samples'], 3)
        self.assertEqual(report['segments'][1]['axis_coverage']['east']['valid_samples'], 2)
        self.assertEqual(report['causal_conclusion'], 'unsupported by this descriptive comparison')
        self.assertTrue(any('causal effect' in limitation for limitation in report['limitations']))
        self.assertEqual(json.loads(json.dumps(report)), report)

    def test_report_rejects_same_selection_or_incompatible_frame_and_clock(self):
        same = dict(self.second, segment_id=self.first['segment_id'])
        with self.assertRaisesRegex(ValueError, 'independent'):
            compare_log_segments(self.first, same)
        for key in ('frame', 'clock'):
            altered = dict(self.second, **{key: 'different'})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'same frame and clock'):
                compare_log_segments(self.first, altered)


if __name__ == '__main__':
    unittest.main()
