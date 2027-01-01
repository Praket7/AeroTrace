import unittest

from aerotrace.frozen_comparison import scalar_metrics
from aerotrace.policy_replay import PolicyComparison
from scripts.frozen_input_fixture import run


class FrozenComparisonTests(unittest.TestCase):
    def test_known_delayed_sequence_and_no_perturbation(self):
        result = run()
        self.assertEqual(result['deliveries'][0]['status'], 'skipped_both_startup')
        self.assertEqual([(r['baseline']['capture_time_ns'], r['delayed']['capture_time_ns'], r['delayed']['age_ns']) for r in result['deliveries'][1:]], [(10, 0, 10), (20, 10, 10), (30, 20, 10)])
        self.assertEqual([(r['baseline'], r['delayed']) for r in result['outputs']], [(2, 1), (5, 3), (9, 6)])
        self.assertEqual(result['metrics'], {'sample_count': 3, 'mean_absolute_deviation': 2, 'max_absolute_deviation': 3, 'first_disagreement_sim_time_ns': 10})
        self.assertEqual(result['no_perturbation_metrics']['max_absolute_deviation'], 0)
        self.assertIsNone(result['no_perturbation_metrics']['first_disagreement_sim_time_ns'])

    def test_threshold_empty_and_invalid(self):
        values = [PolicyComparison(1, 1, 2), PolicyComparison(2, 2, 4)]
        self.assertEqual(scalar_metrics(values, threshold=1)['first_disagreement_sim_time_ns'], 2)
        self.assertIsNone(scalar_metrics([], threshold=0)['mean_absolute_deviation'])
        for output in (float('nan'), float('inf'), True, None):
            with self.subTest(output=output), self.assertRaises(ValueError):
                scalar_metrics([PolicyComparison(1, output, 0)], threshold=0)
        for threshold in (-1, float('nan'), True):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                scalar_metrics(values, threshold=threshold)


if __name__ == '__main__':
    unittest.main()
