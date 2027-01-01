import time
import tempfile
import threading
import unittest
from pathlib import Path

from aerotrace.policy_process import PolicyProcess


class PolicyProcessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'policy.py'
        self.manifest = dict(version=1, name='fixture', model_version='1', inputs=['camera'],
                             update_rate_hz=10, dependencies=[], privileged_simulator_state=False)
        self.request = dict(version=1, frame=dict(frame_id='f', sim_time_ns=0, encoding='rgb8',
                            width_px=1, height_px=1, data=b'abc'))

    def launch(self, timeout=1):
        return PolicyProcess(self.path, self.manifest, dict(x=1, y=1, z=1),
                             allowed_inputs=['camera'], timeout_s=timeout, cpu_seconds=1)

    def wait(self, process):
        until = time.monotonic() + 3
        while time.monotonic() < until:
            result = process.poll()
            if result is not None or not process.busy:
                return result
            time.sleep(.01)
        self.fail('policy subprocess did not finish within test bound')

    def test_valid_result_and_nonzero_exit(self):
        process = self.launch()
        try:
            self.path.write_text("def policy(request):\n return {'version':1,'velocity_ned_m_s':{'x':0,'y':0,'z':0},'diagnostics':{}}\n")
            request_id = process.submit(self.request)
            result = self.wait(process)
            self.assertEqual(result[0], request_id)
            self.assertIsNone(result[2])
            self.path.write_text('raise RuntimeError("fixture exit")\n')
            process.submit(self.request)
            result = self.wait(process)
            self.assertIsNotNone(result[2])
        finally:
            process.close()

    def test_wall_timeout_and_stale_result(self):
        process = self.launch(timeout=.15)
        try:
            self.path.write_text('import time\ndef policy(request):\n time.sleep(2)\n')
            request_id = process.submit(self.request)
            self.assertEqual(process.supersede(), request_id)
            self.assertIsNone(self.wait(process))  # Superseded completion is discarded.
            process.submit(self.request)
            result = self.wait(process)
            self.assertIsNotNone(result[2])
            self.assertEqual(type(result[2]).__name__, 'TimeoutError')
        finally:
            process.close()

    def test_monotonic_schedule_delay_and_deadline_miss(self):
        self.path.write_text("def policy(request):\n return {'version':1,'velocity_ned_m_s':{'x':0,'y':0,'z':0},'diagnostics':{}}\n")
        values = iter((100, 145, 210, 220))
        lock = threading.Lock()

        def clock_ns():
            with lock:
                return next(values)

        process = PolicyProcess(self.path, self.manifest, dict(x=1, y=1, z=1),
                                allowed_inputs=['camera'], timeout_s=1, cpu_seconds=1,
                                clock_ns=clock_ns)
        try:
            process.submit(self.request, scheduled_at_ns=90, deadline_ns=200)
            self.assertIsNotNone(self.wait(process))
            record = process.timing_records[0]
            self.assertEqual(record['started_at_ns'], 145)
            self.assertEqual(record['scheduling_delay_ns'], 55)
            self.assertEqual(record['finished_at_ns'], 210)
            self.assertTrue(record['deadline_missed'])
            self.assertGreaterEqual(process.measurement_overhead_ns, 0)
        finally:
            process.close()


if __name__ == '__main__':
    unittest.main()
