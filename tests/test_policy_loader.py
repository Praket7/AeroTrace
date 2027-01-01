import tempfile
import unittest
from pathlib import Path

from aerotrace.policy_loader import PolicyExecutionError, run_plugin


class PolicyLoaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.plugin = Path(self.tmp.name) / 'policy.py'
        self.plugin.write_text("def policy(request):\n    return {'version': 1, 'velocity_ned_m_s': {'x': 0, 'y': 0, 'z': 0}, 'diagnostics': {'source': 'fixture'}}\n")
        self.manifest = dict(version=1, name='fixture', model_version='1', inputs=['camera'],
                             update_rate_hz=10, dependencies=[], privileged_simulator_state=False)
        self.request = dict(version=1, frame=dict(frame_id='f', sim_time_ns=0, encoding='rgb8',
                            width_px=1, height_px=1, data=b'abc'))
        self.kwargs = dict(allowed_inputs=['camera'], timeout_s=2, cpu_seconds=1)

    def run_fixture(self):
        return run_plugin(self.plugin, self.manifest, self.request, dict(x=1, y=1, z=1), **self.kwargs)

    def test_fixture_loads(self):
        self.assertEqual(self.run_fixture()['diagnostics']['source'], 'fixture')

    def test_documented_fixture(self):
        self.plugin = Path(__file__).resolve().parent.parent / 'fixtures/policies/zero_velocity.py'
        self.assertEqual(self.run_fixture()['diagnostics']['source'], 'synthetic fixture')

    def test_cpu_limit(self):
        self.plugin.write_text('def policy(request):\n    while True: pass\n')
        self.kwargs['timeout_s'] = 5
        with self.assertRaises(PolicyExecutionError):
            self.run_fixture()

    def test_incompatible_and_unauthorized_before_import(self):
        marker = Path(self.tmp.name) / 'imported'
        self.plugin.write_text(f"open({str(marker)!r}, 'w').write('called')\n")
        self.manifest['version'] = 2
        with self.assertRaises(ValueError):
            self.run_fixture()
        self.manifest['version'] = 1
        self.kwargs['allowed_inputs'] = []
        with self.assertRaises(ValueError):
            self.run_fixture()
        self.assertFalse(marker.exists())

    def test_deadline_covers_import_and_invocation(self):
        self.kwargs['timeout_s'] = 0.2
        for source in ('import time; time.sleep(10)', 'import time\ndef policy(request):\n    time.sleep(10)'):
            self.plugin.write_text(source)
            with self.subTest(source=source), self.assertRaises(TimeoutError):
                self.run_fixture()

    def test_bad_response_and_worker_failure(self):
        for source in ("def policy(request):\n    return {'version': 2}", 'raise RuntimeError()'):
            self.plugin.write_text(source)
            with self.subTest(source=source), self.assertRaises(PolicyExecutionError):
                self.run_fixture()


if __name__ == '__main__':
    unittest.main()
