import unittest
from pathlib import Path

from aerotrace.mission_evaluation import evaluate


ROOT = Path(__file__).resolve().parents[1]


class MissionEvaluationTests(unittest.TestCase):
    def test_labeled_rates_and_coverage_exclude_unlabeled_sequence(self):
        result = evaluate(ROOT / 'fixtures/baseline_mission/held-out-evaluation-synthetic.json')
        self.assertEqual(result['metrics'], {
            'sequences_total': 3, 'sequences_with_labeled_outcome': 2,
            'outcome_coverage': 2 / 3, 'successes': 1, 'failures': 1,
            'success_rate_labeled': 0.5, 'failure_rate_labeled': 0.5,
        })

    def test_zero_labeled_outcomes_has_null_rates(self):
        result = evaluate({'version': 1, 'policy_kind': 'baseline', 'split': 'held_out',
                           'sequences': [{'sequence_id': 'no-label', 'outcome': None}]})
        self.assertEqual(result['metrics']['outcome_coverage'], 0)
        self.assertIsNone(result['metrics']['success_rate_labeled'])
        self.assertIsNone(result['metrics']['failure_rate_labeled'])

    def test_rejects_unproven_or_non_held_out_outcomes(self):
        base = {'version': 1, 'policy_kind': 'baseline', 'split': 'held_out', 'sequences': []}
        for changes in (
            {'policy_kind': 'candidate', 'sequences': [{'sequence_id': 'a', 'outcome': 'success', 'outcome_basis': 'x'}]},
            {'split': 'calibration', 'sequences': [{'sequence_id': 'a', 'outcome': None}]},
            {'sequences': [{'sequence_id': 'a', 'outcome': 'success'}]},
            {'sequences': [{'sequence_id': 'a', 'outcome': 'unknown'}]},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                evaluate(base | changes)


if __name__ == '__main__':
    unittest.main()
