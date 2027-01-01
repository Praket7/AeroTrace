import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace.native_mission import (OwnedSITL, _fresh_attitude_transform,
                                      load_calibration, require_loopback_identity)


class FakeProcess:
    pid = 1234
    args = ['make', 'px4_sitl', 'gz_x500_mono_cam']
    def __init__(self, *_args, **_kwargs):
        self.code = None
        self.terminated = False
    def poll(self): return self.code
    def terminate(self): self.terminated = True; self.code = 0
    def wait(self, timeout=None): return self.code
    def kill(self): self.terminated = True; self.code = -9


class NativeMissionTests(unittest.TestCase):
    def test_visual_attitude_transform_requires_fresh_sample(self):
        attitude = {'quaternion_wxyz': (1.0, 0.0, 0.0, 0.0),
                    'received_monotonic_s': 4.9}
        transform = _fresh_attitude_transform(attitude, 5.0, .2)
        self.assertEqual(transform.rotation, ((1.0, 0.0, 0.0),
                                              (0.0, 1.0, 0.0),
                                              (0.0, 0.0, 1.0)))
        with self.assertRaisesRegex(TimeoutError, 'stale or unavailable'):
            _fresh_attitude_transform(attitude, 5.2, .2)

    def test_owned_launch_identity_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'Makefile').touch()
            process = FakeProcess()
            launch = {}
            def popen(*args, **kwargs):
                launch.update(kwargs)
                return process
            owner = OwnedSITL(directory, env={'CUSTOM_FLAG': 'yes'}, popen=popen).start()
            identity = owner.assert_owned_and_running()
            self.assertEqual(identity['pid'], 1234)
            self.assertEqual(identity['process_group_id'], 1234)
            self.assertEqual(launch['env']['GZ_PARTITION'], identity['gazebo_partition'])
            self.assertEqual(launch['env']['AEROTRACE_OWNER_ID'], identity['owner_id'])
            self.assertEqual(launch['env']['CUSTOM_FLAG'], 'yes')
            self.assertEqual(launch['stdin'], __import__('subprocess').PIPE)
            self.assertTrue(launch['start_new_session'])
            def terminate_group(_pid, _signal):
                process.terminated = True
                process.code = 0
            with patch('aerotrace.native_mission.os.killpg', side_effect=terminate_group) as killpg:
                owner.close()
            self.assertTrue(process.terminated)
            killpg.assert_called_once_with(1234, __import__('signal').SIGTERM)

    def test_rejects_remote_or_unexpected_vehicle_identity(self):
        self.assertTrue(require_loopback_identity(('127.0.0.1', 14555), 1, 1))
        for address, system, component in ((('192.0.2.1', 14555), 1, 1),
                                            (('127.0.0.1', 14555), 2, 1),
                                            (('127.0.0.1', 14555), 1, 2)):
            with self.assertRaises(ValueError):
                require_loopback_identity(address, system, component)

    def test_interrupted_process_creation_closes_owned_log(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'Makefile').touch()
            log = Path(directory, 'launch.log')
            def interrupted(*_args, **_kwargs): raise KeyboardInterrupt()
            owner = OwnedSITL(directory, log_path=log, popen=interrupted)
            with self.assertRaises(KeyboardInterrupt): owner.start()
            self.assertIsNone(owner._log)
            self.assertIsNone(owner.process)

    def test_calibration_is_required_and_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'calibration.json')
            path.write_text('{"schema_version":1,"clock":{"mapping":"offset_ns",'
                            '"source_clock":"gz_sim","offset_ns":12,"slope":1.0,'
                            '"sample_count":5,"uncertainty_ns":8,'
                            '"uncertainty_semantics":"paired event bound"},'
                            '"velocity_transform":{"source_origin":"body",'
                            '"target_origin":"px4_local_origin","rotation":'
                            '[[1,0,0],[0,1,0],[0,0,1]],"translation_m":[0,0,0]},'
                            '"raw_evidence":{"sha256":"' + 'a' * 64 + '"}}')
            calibration = load_calibration(path)
            self.assertEqual(calibration.map_time('gz_sim', 8), 20)
            with self.assertRaisesRegex(ValueError, 'does not match'):
                calibration.map_time('unmapped', 8)

    def test_shared_identity_requires_consistent_mapping_bounds_and_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'calibration.json')
            value = {'schema_version': 1, 'clock': {'mapping': 'shared_clock_identity',
                'source_clock': 'gazebo_sim_time_ns', 'offset_ns': 0, 'slope': 1.0,
                'sample_count': 5, 'clock_sample_count': 8, 'observed_bounds_ns': [100, 800],
                'uncertainty_ns': None, 'uncertainty_semantics': 'unquantified shared domain'},
                'velocity_transform': {'source_origin': 'body', 'target_origin': 'ned',
                    'rotation': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'translation_m': [0, 0, 0]},
                'raw_evidence': {'sha256': 'b' * 64}}
            path.write_text(__import__('json').dumps(value))
            identity = load_calibration(path)
            self.assertEqual(identity.map_time('gazebo_sim_time_ns', 25), 25)
            for field, bad in (('offset_ns', 1), ('slope', 1.001), ('observed_bounds_ns', [800, 100]),
                               ('uncertainty_ns', 0)):
                invalid = __import__('copy').deepcopy(value)
                invalid['clock'][field] = bad
                path.write_text(__import__('json').dumps(invalid))
                with self.assertRaises(ValueError):
                    load_calibration(path)
            invalid = __import__('copy').deepcopy(value)
            invalid['raw_evidence']['sha256'] = 'not-a-digest'
            path.write_text(__import__('json').dumps(invalid))
            with self.assertRaisesRegex(ValueError, 'raw_evidence'):
                load_calibration(path)


if __name__ == '__main__':
    unittest.main()
