import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace.native_mission import OwnedSITL, load_calibration, require_loopback_identity


class FakeProcess:
    pid = 1234
    args = ['make', 'px4_sitl', 'gz_x500_mono_cam']
    def __init__(self, *_args, **_kwargs):
        self.code = None
        self.terminated = False
    def poll(self): return self.code
    def terminate(self): self.terminated = True; self.code = 0
    def wait(self, timeout=None): return self.code


class NativeMissionTests(unittest.TestCase):
    def test_owned_launch_identity_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'Makefile').touch()
            process = FakeProcess()
            owner = OwnedSITL(directory, popen=lambda *a, **k: process).start()
            self.assertEqual(owner.assert_owned_and_running()['pid'], 1234)
            def terminate_group(_pid, _signal):
                process.terminated = True
                process.code = 0
            with patch('aerotrace.native_mission.os.killpg', side_effect=terminate_group):
                owner.close()
            self.assertTrue(process.terminated)

    def test_rejects_remote_or_unexpected_vehicle_identity(self):
        self.assertTrue(require_loopback_identity(('127.0.0.1', 14555), 1, 1))
        for address, system, component in ((('192.0.2.1', 14555), 1, 1),
                                            (('127.0.0.1', 14555), 2, 1),
                                            (('127.0.0.1', 14555), 1, 2)):
            with self.assertRaises(ValueError):
                require_loopback_identity(address, system, component)

    def test_calibration_is_required_and_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'calibration.json')
            path.write_text('{"schema_version":1,"clock":{"mapping":"offset_ns",'
                            '"source_clock":"gz_sim","offset_ns":12},'
                            '"velocity_transform":{"source_origin":"body",'
                            '"target_origin":"px4_local_origin","rotation":'
                            '[[1,0,0],[0,1,0],[0,0,1]],"translation_m":[0,0,0]}}')
            calibration = load_calibration(path)
            self.assertEqual(calibration.map_time('gz_sim', 8), 20)
            with self.assertRaisesRegex(ValueError, 'does not match'):
                calibration.map_time('unmapped', 8)


if __name__ == '__main__':
    unittest.main()
