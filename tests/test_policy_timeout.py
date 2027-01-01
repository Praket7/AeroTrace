import unittest

from aerotrace.policy_timeout import SimulatedPolicySupervisor


class PolicyTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.manifest = dict(version=1, name='fixture', model_version='1', inputs=['camera'],
                             update_rate_hz=10, dependencies=[], privileged_simulator_state=False)
        self.request = dict(version=1, frame=dict(frame_id='f', sim_time_ns=0, encoding='rgb8',
                            width_px=1, height_px=1, data=b'\0\0\0'))
        self.response = dict(version=1, velocity_ned_m_s=dict(x=1, y=0, z=0), diagnostics={})
        self.s = SimulatedPolicySupervisor(self.manifest, dict(x=1, y=1, z=1), 10)

    def test_timeout_late_response_and_recovery(self):
        first = self.s.start(self.request, 0)
        self.assertTrue(self.s.complete(first, self.response, 9))
        second = self.s.start(self.request, 10)
        self.assertEqual(self.s.tick(19)['x'], 1)
        self.assertEqual(self.s.tick(20), dict(x=0, y=0, z=0))
        self.assertFalse(self.s.complete(second, self.response, 21))
        third = self.s.start(self.request, 22)
        self.assertFalse(self.s.complete(second, self.response, 23))
        self.assertTrue(self.s.complete(third, self.response, 24))
        self.assertEqual(self.s.output['x'], 1)
        self.assertEqual([e['type'] for e in self.s.events],
                         ['policy_recovered', 'policy_timeout', 'policy_recovered'])
        self.assertEqual(self.s.events[1], dict(type='policy_timeout', request_id=second, time_ns=20, deadline_ns=20))

    def test_deadline_wins_and_invalid_response_does_not_recover(self):
        first = self.s.start(self.request, 0)
        with self.assertRaises(ValueError):
            self.s.complete(first, {}, 1)
        self.assertFalse(self.s.complete(first, self.response, 10))
        self.assertEqual(self.s.output['x'], 0)
        self.assertEqual(self.s.events[0]['type'], 'policy_timeout')
        with self.assertRaises(ValueError):
            self.s.tick(9)

    def test_snapshots_and_pending(self):
        first = self.s.start(self.request, 0)
        self.request['frame']['data'] = b''
        with self.assertRaises(ValueError):
            self.s.start(self.request, 1)
        self.assertTrue(self.s.complete(first, self.response, 2))
        self.s.output['x'] = 9
        self.s.events.clear()
        self.assertEqual(self.s.output['x'], 1)
        self.assertEqual(len(self.s.events), 1)


if __name__ == '__main__':
    unittest.main()
