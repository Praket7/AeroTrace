import unittest

from aerotrace.trajectory_metrics import trajectory_error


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


if __name__ == '__main__':
    unittest.main()
