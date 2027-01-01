import unittest

from aerotrace.replay_index import IndexedSample
from aerotrace.replay_state import ReplayState


def reduce_event(state, event):
    state['total'] += event.payload['delta']
    state['sequence'].append((event.stream, event.payload['delta']))
    return state


class ReplayStateTests(unittest.TestCase):
    def test_sequential_and_random_seeks_match_full_reconstruction(self):
        events = [IndexedSample(20, 'policy', {'delta': 3}),
                  IndexedSample(10, 'camera', {'delta': 1}),
                  IndexedSample(20, 'camera', {'delta': -2}),
                  IndexedSample(35, 'policy', {'delta': 4})]
        initial = {'total': 10, 'sequence': []}
        sequential = ReplayState(events, initial, reduce_event)
        expected = {t: sequential.seek(t) for t in (0, 9, 10, 19, 20, 21, 35, 50)}
        random = ReplayState(events, initial, reduce_event)
        for t in (35, 10, 50, 20, 0, 21, 9, 19, 20):
            self.assertEqual(random.seek(t), expected[t])
        self.assertEqual(expected[20]['sequence'], [('camera', 1), ('policy', 3), ('camera', -2)])
        self.assertEqual(expected[20]['total'], 12)
        self.assertEqual(initial, {'total': 10, 'sequence': []})
        self.assertEqual(events[0].payload, {'delta': 3})

    def test_isolation_and_empty_events(self):
        events = [IndexedSample(1, 'x', {'delta': 2})]
        initial = {'total': 0, 'sequence': []}
        replay = ReplayState(events, initial, reduce_event)
        events[0].payload['delta'] = 100
        initial['total'] = 100
        result = replay.seek(1)
        result['sequence'].clear()
        self.assertEqual(replay.seek(1), {'total': 2, 'sequence': [('x', 2)]})
        self.assertEqual(ReplayState([], {'total': 0, 'sequence': []}, reduce_event).seek(100),
                         {'total': 0, 'sequence': []})

    def test_reducer_failure_does_not_commit_partial_progress(self):
        fail = [True]
        def reducer(state, event):
            if event.sim_time_ns == 2 and fail[0]:
                raise RuntimeError('failed')
            return reduce_event(state, event)
        replay = ReplayState([IndexedSample(1, 'x', {'delta': 1}),
                              IndexedSample(2, 'x', {'delta': 2})],
                             {'total': 0, 'sequence': []}, reducer)
        with self.assertRaises(RuntimeError):
            replay.seek(2)
        fail[0] = False
        self.assertEqual(replay.seek(2)['total'], 3)
        for bad in (-1, True, 1.2):
            with self.assertRaises(ValueError):
                replay.seek(bad)
        with self.assertRaises(ValueError):
            ReplayState([], {}, None)


if __name__ == '__main__':
    unittest.main()
