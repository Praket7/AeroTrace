import copy
import unittest

from aerotrace.policy_adapter import invoke


class PolicyAdapterTest(unittest.TestCase):
    def setUp(self):
        self.manifest = dict(version=1, name='fixture', model_version='1', inputs=['camera'],
                             update_rate_hz=10, dependencies=[], privileged_simulator_state=False)
        self.request = dict(version=1, frame=dict(frame_id='f1', sim_time_ns=123,
                            encoding='rgb8', width_px=1, height_px=1, data=b'\x00\x01\x02'))
        self.limits = dict(x=1, y=2, z=3)
        self.response = dict(version=1, velocity_ned_m_s=dict(x=1, y=-2, z=0),
                             diagnostics={'source': 'synthetic'})

    def run_policy(self, response):
        return invoke(lambda _: response, self.manifest, self.request, self.limits)

    def test_valid_and_snapshot(self):
        result = self.run_policy(self.response)
        self.response['velocity_ned_m_s']['x'] = 0
        self.assertEqual(result['velocity_ned_m_s']['x'], 1)

    def test_malformed_responses(self):
        for response in (None, {}, {**self.response, 'version': True},
                         {**self.response, 'version': 2},
                         {**self.response, 'extra': 1},
                         {**self.response, 'velocity_ned_m_s': {'x': 0}},
                         *({**self.response, 'velocity_ned_m_s': dict(x=x, y=0, z=0)}
                           for x in (float('nan'), float('inf'), True, 1.01, '0')),
                         {**self.response, 'diagnostics': {'bad': 4}},
                         {**self.response, 'diagnostics': {'x': 'a' * 257}}):
            with self.subTest(response=response), self.assertRaises(ValueError):
                self.run_policy(response)

    def test_privileges_and_input_validation(self):
        with self.assertRaises(ValueError):
            invoke(lambda _: self.response, self.manifest, {**self.request, 'simulator_state': {}}, self.limits)
        oracle = {**self.manifest, 'inputs': ['camera', 'simulator_state'], 'privileged_simulator_state': True}
        self.assertEqual(invoke(lambda _: self.response, oracle,
                                {**self.request, 'simulator_state': {'pose': 'fixture'}}, self.limits), self.response)
        for request in ({**self.request, 'version': 2},
                        {**self.request, 'frame': {**self.request['frame'], 'data': b''}}):
            with self.assertRaises(ValueError):
                invoke(lambda _: self.response, self.manifest, request, self.limits)
        with self.assertRaises(ValueError):
            invoke(lambda _: self.response, {**self.manifest, 'inputs': ['camera', 'simulator_state']}, self.request, self.limits)

    def test_undeclared_inputs_never_reach_policy(self):
        calls = []
        def policy(request):
            calls.append(request)
            return self.response
        for request in ({**self.request, 'simulator_state': {}},
                        {**self.request, 'estimated_state': {}},
                        {**self.request, 'frame': {**self.request['frame'], 'ground_truth': {}}}):
            with self.subTest(request=request), self.assertRaises(ValueError):
                invoke(policy, self.manifest, request, self.limits)
        self.assertEqual(calls, [])

    def test_policy_cannot_mutate_request_or_limits(self):
        before = copy.deepcopy(self.request)
        def policy(request):
            request['frame']['frame_id'] = 'changed'
            return self.response
        invoke(policy, self.manifest, self.request, self.limits)
        self.assertEqual(self.request, before)
        with self.assertRaises(ValueError):
            invoke(policy, self.manifest, self.request, {'x': 0, 'y': 1, 'z': 1})


if __name__ == '__main__':
    unittest.main()
