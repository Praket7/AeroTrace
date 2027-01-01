import unittest

from aerotrace.policy_replay import compare_from_reset
from aerotrace.replay_index import IndexedSample


def sample(t, value):
    return IndexedSample(t, 'policy_input', {'frame': value})


def recurrent(state, event):
    state['sum'] += event.payload['frame']
    return state, state['sum']


class PolicyReplayTests(unittest.TestCase):
    def test_replays_history_from_matching_reset_and_keeps_branches_separate(self):
        baseline = [sample(10, 2), sample(20, 3), sample(20, 4)]
        changed = [sample(10, 2), sample(20, 9), sample(20, 4)]
        initial = {'sum': 1}
        results = compare_from_reset(baseline, changed, initial_state=initial, step=recurrent)
        self.assertEqual([(x.baseline_output, x.perturbed_output) for x in results],
                         [(3, 3), (6, 12), (10, 16)])
        self.assertEqual(initial, {'sum': 1})
        self.assertEqual(baseline[1].payload, {'frame': 3})
        repeat = compare_from_reset(baseline, baseline, initial_state=initial, step=recurrent)
        self.assertTrue(all(x.baseline_output == x.perturbed_output for x in repeat))

    def test_isolated_frame_is_not_equivalent_to_history(self):
        sequence = [sample(1, 7), sample(2, 3)]
        full = compare_from_reset(sequence, sequence, initial_state={'sum': 0}, step=recurrent)
        isolated = compare_from_reset(sequence[-1:], sequence[-1:],
                                      initial_state={'sum': 0}, step=recurrent)
        self.assertEqual(full[-1].baseline_output, 10)
        self.assertEqual(isolated[-1].baseline_output, 3)
        self.assertNotEqual(full[-1].baseline_output, isolated[-1].baseline_output)

    def test_rejects_unmatched_or_unordered_invocations(self):
        a = [sample(1, 1), sample(2, 2)]
        for b in ([sample(1, 1)], [sample(1, 1), sample(3, 2)],
                  [sample(2, 2), sample(1, 1)],
                  [sample(1, 1), IndexedSample(2, 'other', {})]):
            with self.subTest(b=b), self.assertRaises(ValueError):
                compare_from_reset(a, b, initial_state={}, step=recurrent)
        with self.assertRaises(ValueError):
            compare_from_reset([], [], initial_state={}, step=None)


if __name__ == '__main__':
    unittest.main()
