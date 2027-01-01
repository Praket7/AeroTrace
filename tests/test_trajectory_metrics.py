import unittest

from aerotrace.trajectory_metrics import trajectory_error, trajectory_profile


class TrajectoryMetricsTest(unittest.TestCase):
    def metric(self, actual, reference):
        return trajectory_error(actual, reference, frame='world ENU', clock='simulation')

    def test_hand_calculated_position_and_tracking(self):
        truth = [(0, (0, 0, 0)), (10, (1, 2, 2))]
        estimate = [(0, (3, 4, 0)), (10, (1, 2, 2))]
        result = self.metric(estimate, truth)
        self.assertEqual([r['error_m'] for r in result['samples']], [5, 0])
        self.assertEqual(result['mean_error_m'], 2.5)
        self.assertAlmostEqual(result['rmse_m'], (25 / 2) ** .5)
        self.assertEqual(result['max_error_m'], 5)
        tracking = self.metric(truth, [(0, (0, 0, 0)), (10, (1, 0, 0))])
        self.assertAlmostEqual(tracking['samples'][1]['error_m'], 8 ** .5)
        self.assertEqual(tracking['frame'], 'world ENU')
        self.assertEqual(tracking['time_unit'], 'ns')

    def test_missing_and_no_interpolation(self):
        result = self.metric([(0, (0, 0, 0)), (10, None)], [(1, (0, 0, 0)), (10, (1, 0, 0))])
        self.assertEqual((result['matched_count'], result['missing_count']), (0, 3))
        self.assertIsNone(result['rmse_m'])
        self.assertEqual([(r['missing_actual'], r['missing_reference']) for r in result['samples']], [(False, True), (True, False), (True, False)])
        self.assertIsNone(self.metric([], [])['mean_error_m'])

    def test_invalid_inputs(self):
        for samples in [[(0, (0, 0, 0)), (0, None)], [(-1, None)], [(0, (float('nan'), 0, 0))], [(0, (1, 2))], [(True, None)]]:
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                self.metric(samples, [])
        with self.assertRaises(ValueError):
            trajectory_error([], [], frame='', clock='simulation')

    def test_profile_reports_axis_coverage_and_reset_safe_path(self):
        result = trajectory_profile([
            {'time_ns': 0, 'position_m': (0, None, 1), 'reset_counters': {'xy': 0}},
            {'time_ns': 10, 'position_m': (3, None, 2), 'reset_counters': {'xy': 0}},
            {'time_ns': 30, 'position_m': (8, None, 3), 'reset_counters': {'xy': 1}},
            {'time_ns': 40, 'position_m': (9, 2, 4), 'reset_counters': {'xy': 1}},
        ], frame='px4_local_ned', clock='px4_boot_clock_unaligned', reset_counter_fields=['xy'])
        self.assertEqual(result['sample_count'], 4)
        self.assertEqual(result['duration_ns'], 40)
        self.assertEqual(result['reset_boundary_pair_count'], 1)
        self.assertEqual(result['axes']['north']['range_m'], 9)
        self.assertEqual(result['axes']['east']['valid_sample_count'], 1)
        self.assertIsNone(result['axes']['down']['first_to_last_displacement_m'])
        self.assertEqual(result['complete_3d_adjacent_pair_count'], 0)
        self.assertIsNone(result['observed_3d_path_length_m'])
        self.assertIn('no reference truth', result['alignment'])

    def test_profile_rejects_nonincreasing_times_and_nonfinite_coordinates(self):
        samples = [{'time_ns': 0, 'position_m': (0, 0, 0)}]
        with self.assertRaises(ValueError):
            trajectory_profile(samples + samples, frame='NED', clock='boot')
        with self.assertRaises(ValueError):
            trajectory_profile([{'time_ns': 0, 'position_m': (float('inf'), None, 0)}], frame='NED', clock='boot')

    def test_profile_displacement_stays_undefined_when_reset_occurs_inside_missing_data(self):
        result = trajectory_profile([
            {'time_ns': 0, 'position_m': (0, 0, 0), 'reset_counters': {'xy': 0}},
            {'time_ns': 1, 'position_m': (None, None, None), 'reset_counters': {'xy': 1}},
            {'time_ns': 2, 'position_m': (2, 2, 2), 'reset_counters': {'xy': 0}},
        ], frame='px4_local_ned', clock='boot', reset_counter_fields=['xy'])
        self.assertIsNone(result['axes']['north']['first_to_last_displacement_m'])
        self.assertEqual(result['reset_boundary_pair_count'], 2)


if __name__ == '__main__':
    unittest.main()
