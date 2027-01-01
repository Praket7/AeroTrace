import unittest

from aerotrace.mission_comparison import RunOutcome, compare_mission_outcomes
from aerotrace.mission_outcome import MissionOutcome


class MissionComparisonTests(unittest.TestCase):
    def test_comparison_and_undefined_values(self):
        result = compare_mission_outcomes([
            RunOutcome('baseline', 'success', 20, 10),
            RunOutcome('delay', 'failure', 50, 0, 'timeout'),
            RunOutcome('repeat', 'failure', None, None),
            RunOutcome('unfinished', 'running', 5, None),
            RunOutcome('missing', None, None, None),
        ])
        self.assertEqual((result['run_count'], result['terminal_count'], result['success_count']), (5, 3, 1))
        self.assertAlmostEqual(result['success_rate'], 1 / 3)
        self.assertEqual(result['failure_reason_counts'], {'timeout': 1})
        self.assertEqual(result['failure_reason_undefined_count'], 1)
        self.assertEqual(result['runs'][0]['dwell_ns'], 10)
        self.assertIsNone(result['runs'][2]['duration_ns'])
        self.assertIsNone(result['runs'][3]['success'])
        self.assertIsNone(result['runs'][4]['failure_reason'])

    def test_empty_and_no_terminal(self):
        for runs in ([], [RunOutcome('a', 'running', 0, 0)]):
            self.assertIsNone(compare_mission_outcomes(runs)['success_rate'])

    def test_existing_outcome_and_validation(self):
        outcome = MissionOutcome(start_ns=0, tolerance_m=1, dwell_ns=0,
                                 timeout_ns=10, max_gap_ns=1).update(0, 0)
        run = RunOutcome('a', outcome.status, outcome.elapsed_ns, outcome.dwell_ns, outcome.reason)
        self.assertTrue(compare_mission_outcomes([run])['runs'][0]['success'])
        invalid = [RunOutcome('', 'success', 0, 0), RunOutcome('a', 'bad', 0, 0),
                   RunOutcome('a', 'failure', -1, 0), RunOutcome('a', 'success', True, 0),
                   RunOutcome('a', 'success', 0, 0, 'timeout'), RunOutcome('a', 'failure', 0, 0, ' ')]
        for run in invalid:
            with self.subTest(run=run), self.assertRaises(ValueError):
                compare_mission_outcomes([run])
        with self.assertRaises(ValueError):
            compare_mission_outcomes([run, run])


if __name__ == '__main__':
    unittest.main()
