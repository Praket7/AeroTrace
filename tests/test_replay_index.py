import unittest

from aerotrace.replay_index import IndexedSample, ReplayIndex


class ReplayIndexTests(unittest.TestCase):
    def test_order_ties_boundaries_and_isolation(self):
        payload = {'frame': [1]}
        samples = [IndexedSample(20, 'camera', {'id': 'a'}),
                   IndexedSample(10, 'pose', payload),
                   IndexedSample(20, 'camera', {'id': 'b'}),
                   IndexedSample(20, 'pose', {'id': 'c'})]
        index = ReplayIndex(samples)
        self.assertEqual([s.payload.get('id') for s in index.between(20, 20)], ['a', 'b', 'c'])
        self.assertEqual([s.payload['id'] for s in index.seek('camera', 20, max_age_ns=0)], ['a', 'b'])
        self.assertEqual(index.between(0, 9), [])
        self.assertEqual(index.between(21, 30), [])
        result = index.seek('pose', 10, max_age_ns=0)
        result[0].payload['frame'].append(2)
        self.assertEqual(index.seek('pose', 10, max_age_ns=0)[0].payload, {'frame': [1]})
        self.assertEqual(payload, {'frame': [1]})

    def test_missing_intervals_and_seek_edges(self):
        index = ReplayIndex([IndexedSample(10, 'camera', 'first'), IndexedSample(30, 'camera', 'second')])
        self.assertEqual(index.seek('camera', 9, max_age_ns=100), [])
        self.assertEqual(index.seek('camera', 20, max_age_ns=10)[0].payload, 'first')
        self.assertEqual(index.seek('camera', 21, max_age_ns=10), [])
        self.assertEqual(index.between(11, 29), [])
        self.assertEqual(index.seek('camera', 30, max_age_ns=0)[0].payload, 'second')
        self.assertEqual(index.seek('camera', 31, max_age_ns=0), [])
        self.assertEqual(index.seek('unknown', 30, max_age_ns=10), [])
        self.assertEqual(ReplayIndex([]).seek('camera', 0, max_age_ns=0), [])

    def test_invalid_times_and_intervals(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ReplayIndex([IndexedSample(value, 'camera', None)])
        index = ReplayIndex([])
        with self.assertRaises(ValueError):
            index.between(2, 1)
        with self.assertRaises(ValueError):
            index.seek('camera', 0, max_age_ns=-1)
        with self.assertRaises(ValueError):
            ReplayIndex([IndexedSample(0, '', None)])


if __name__ == '__main__':
    unittest.main()
