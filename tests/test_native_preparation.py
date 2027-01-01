import unittest

from aerotrace.native_preparation import (PreparationError, calibration_snapshot,
                                          fit_clock, quaternion_rotation_wxyz)


class NativePreparationTests(unittest.TestCase):
    def samples(self):
        return [{'source_ns': i * 1_000_000_000,
                 'sim_time_ns': i * 1_000_000_000 + 4_000_000}
                for i in range(1, 7)]

    def test_clock_fit_and_uncertainty(self):
        result = fit_clock(self.samples())
        self.assertEqual(result['offset_ns'], 4_000_000)
        self.assertEqual(result['sample_count'], 6)
        self.assertLessEqual(result['uncertainty_ns'], 1)

    def test_rejects_sparse_duplicate_and_unstable_clocks(self):
        with self.assertRaisesRegex(PreparationError, 'five'):
            fit_clock(self.samples()[:4])
        duplicate = self.samples()
        duplicate[2] = dict(duplicate[1])
        with self.assertRaisesRegex(PreparationError, 'repeated'):
            fit_clock(duplicate)
        unstable = [{'source_ns': i * 1_000_000_000, 'sim_time_ns': i * 1_100_000_000}
                    for i in range(1, 7)]
        with self.assertRaisesRegex(PreparationError, 'rate'):
            fit_clock(unstable)

    def test_rejects_jitter_beyond_uncertainty_gate(self):
        rows = self.samples()
        rows[2]['sim_time_ns'] += 50_000_000
        with self.assertRaisesRegex(PreparationError, 'residual'):
            fit_clock(rows)

    def test_attitude_is_measured_rotation_and_bad_values_fail(self):
        self.assertEqual(quaternion_rotation_wxyz([1, 0, 0, 0]),
                         [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        with self.assertRaisesRegex(PreparationError, 'unit'):
            quaternion_rotation_wxyz([2, 0, 0, 0])

    def test_snapshot_requires_explicit_origins_and_observations(self):
        clock = fit_clock(self.samples())
        result = calibration_snapshot(attitude_wxyz=[1, 0, 0, 0],
            position_ned_m=[1.0, 2.0, -3.0], body_origin='PX4 vehicle body origin',
            ned_origin='PX4 local NED estimator origin', clock_source='gz world clock', clock=clock)
        self.assertEqual(result['velocity_transform']['translation_m'], [1.0, 2.0, -3.0])
        self.assertIn('single observed', result['snapshot_limitations'])
        with self.assertRaisesRegex(PreparationError, 'origin definitions'):
            calibration_snapshot(attitude_wxyz=[1, 0, 0, 0], position_ned_m=[0, 0, 0],
                body_origin='', ned_origin='origin', clock_source='clock', clock=clock)


if __name__ == '__main__':
    unittest.main()
