import unittest

from aerotrace.data_adapter import SampleAdapter
from aerotrace.replay_index import IndexedSample


class SampleAdapterTests(unittest.TestCase):
    def test_shared_interface_and_provenance(self):
        samples = [IndexedSample(10, 'pose', {'position_m': [1, 2, 3], 'frame': 'world'})]
        live = SampleAdapter(samples, mode='live', origin='gazebo')
        replay = SampleAdapter(samples, mode='recorded', origin='synthetic_fixture')
        a = live.read('pose', 11, max_age_ns=1)
        b = replay.read('pose', 11, max_age_ns=1)
        self.assertEqual(a.payloads, b.payloads)
        self.assertEqual((a.mode, a.origin), ('live', 'gazebo'))
        self.assertEqual((b.mode, b.origin), ('recorded', 'synthetic_fixture'))
        b.payloads[0]['position_m'][0] = 99
        self.assertEqual(replay.read('pose', 11, max_age_ns=1).payloads[0]['position_m'][0], 1)
        samples[0].payload['position_m'][0] = 88
        self.assertEqual(live.read('pose', 11, max_age_ns=1).payloads[0]['position_m'][0], 1)

    def test_absent_and_explicitly_missing_camera(self):
        adapter = SampleAdapter([IndexedSample(10, 'camera', {'frame_id': 'f1'}),
                                 IndexedSample(20, 'camera', None),
                                 IndexedSample(30, 'camera', {'frame_id': 'f2'})],
                                mode='recorded', origin='synthetic_fixture')
        for t, age, timestamp in [(0, 10, None), (12, 1, None), (20, 10, 20), (25, 10, 20)]:
            result = adapter.read('camera', t, max_age_ns=age)
            self.assertEqual((result.status, result.sample_sim_time_ns, result.payloads),
                             ('missing', timestamp, ()))
        self.assertEqual(adapter.read('camera', 30, max_age_ns=0).payloads[0]['frame_id'], 'f2')
        self.assertEqual(adapter.read('unknown', 30, max_age_ns=0).status, 'missing')

    def test_ties_and_invalid_inputs(self):
        adapter = SampleAdapter([IndexedSample(5, 'camera', {'frame_id': 'f'}),
                                 IndexedSample(5, 'camera', None)], mode='recorded', origin='fixture')
        self.assertEqual(adapter.read('camera', 5, max_age_ns=0).status, 'missing')
        for kwargs in ({'mode': 'replay', 'origin': 'x'}, {'mode': 'recorded', 'origin': ''}):
            with self.assertRaises(ValueError):
                SampleAdapter([], **kwargs)
        for stream, time, age in [('', 0, 0), ('x', -1, 0), ('x', 0, -1)]:
            with self.assertRaises(ValueError):
                adapter.read(stream, time, max_age_ns=age)


if __name__ == '__main__':
    unittest.main()
