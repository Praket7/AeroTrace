import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from aerotrace.native_mission import (DEFAULT_PX4_TELEMETRY_PORT, run_native_capture,
                                      run_native_mission)


ROOT = Path(__file__).resolve().parents[1]


def manifest():
    value = json.loads((ROOT / 'tests/fixtures/synthetic_run/manifest.json').read_text())
    value['provenance'] = {'sources': [{'id': 'test fixture', 'version': '1'}],
                           'configuration': {'fixture': 'native lifecycle test'}, 'files': {}}
    return value


class FakeOwner:
    def __init__(self, _path): self.running = False
    def start(self): self.running = True
    def assert_owned_and_running(self):
        if not self.running: raise RuntimeError('not running')
        return {'pid': 77, 'ownership': 'harness_spawned_process_group'}
    def close(self): self.running = False


class FakeCamera:
    def __init__(self, _topic): self.closed = False
    def start(self): pass
    def receive(self, timeout=0): return SimpleNamespace(data=b'x', topic='/camera', frame_id='f1',
        source_time_ns=1, source_clock='gz', arrival_utc='2027-01-01T00:00:00Z',
        provenance='gazebo_transport', width_px=1, height_px=1, step_bytes=1, encoding='mono8')
    def stats(self): return SimpleNamespace(status='receiving', reason=None)
    def close(self): self.closed = True


class FakeTelemetry:
    address = ('127.0.0.1', 14555)
    def __init__(self, *_a, **_k): self.closed = False
    def recv(self, timeout=0): return SimpleNamespace(sample=SimpleNamespace(source_system=1))
    def close(self): self.closed = True


class FakeRecorder:
    def __init__(self, root, run_manifest, _started):
        self.path = Path(root) / 'run'; self.path.mkdir(parents=True)
        run_manifest = json.loads(json.dumps(run_manifest))
        run_manifest['policy']['disclosure'] = {'inputs': ['camera'],
                                                'privileged_simulator_state': False}
        run_manifest['provenance'] = {'sources': [{'id': 'fixture', 'version': 'test'}],
            'configuration': {'fixture': True}, 'files': {}}
        (self.path / 'manifest.json').write_text(json.dumps(run_manifest))
        (self.path / 'events.jsonl').write_text('')
        self.dropped = 0; self.closed = False
    def record_camera(self, frame):
        with (self.path / 'events.jsonl').open('a') as stream:
            stream.write(json.dumps({'kind': 'camera', 'frame_id': frame.frame_id}) + '\n')
        return True
    def record_telemetry(self, _sample): return True
    def close(self, _ended): self.closed = True


class NativeCliLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.calibration = self.root / 'calibration.json'
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'offset_ns', 'source_clock': 'gz_sim', 'offset_ns': 0,
                'slope': 1.0, 'sample_count': 5, 'uncertainty_ns': 1,
                'uncertainty_semantics': 'sanitized paired event fixture'},
            'velocity_transform': {'source_origin': 'body_frd', 'target_origin': 'local_ned',
                'rotation': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'translation_m': [0, 0, 0]},
            'raw_evidence': {'sha256': 'a' * 64}}))
        self.events = []
    def tearDown(self): self.temp.cleanup()
    def owner_factory(self, path):
        value = FakeOwner(path); self.events.append(value); return value
    def recorder_factory(self, *args):
        value = FakeRecorder(*args); self.events.append(value); return value
    def run_it(self, **kw):
        options = dict(px4_dir=self.root, calibration_path=self.calibration,
            manifest=manifest(), output_root=self.root / 'out', camera_topic='/camera',
            owner_factory=self.owner_factory, camera_factory=FakeCamera,
            telemetry_factory=FakeTelemetry, recorder_factory=self.recorder_factory,
            monotonic=iter([0, 0, 0, 0, 0]).__next__, sleep=lambda _s: None,
            utc_now=lambda: '2027-01-01T00:00:00Z')
        options.update(kw)
        return run_native_capture(**options)
    def test_success_closes_everything_and_writes_truthful_result(self):
        result = self.run_it()
        self.assertEqual(result['status'], 'capture_ready')
        self.assertFalse(result['flight_commands_sent'])
        self.assertEqual(result['clock_alignment'], 'not established')
        self.assertTrue(self.events[0].running is False)
        self.assertTrue(self.events[1].closed)
        self.assertEqual(json.loads((Path(result['recording_path']) / 'native-capture-result.json').read_text()), result)
    def test_missing_calibration_rejected_before_process_start(self):
        with self.assertRaisesRegex(ValueError, 'calibration file is required'):
            self.run_it(calibration_path=self.root / 'missing.json')
        self.assertEqual(self.events, [])
    def test_control_port_conflict_rejected_before_process_start(self):
        for port in (14540, 14580):
            with self.subTest(port=port), self.assertRaisesRegex(ValueError, 'conflicts'):
                self.run_it(mavlink_port=port)
            self.assertEqual(self.events, [])
    def test_default_telemetry_port_matches_pinned_px4_gcs_stream(self):
        self.assertEqual(DEFAULT_PX4_TELEMETRY_PORT, 14550)
    def test_stream_failure_closes_owned_process(self):
        class BrokenCamera(FakeCamera):
            def receive(self, timeout=0): raise OSError('camera disconnected')
        with self.assertRaisesRegex(OSError, 'camera disconnected'):
            self.run_it(camera_factory=BrokenCamera)
        self.assertFalse(self.events[0].running)
        self.assertTrue(self.events[1].closed)
    def test_recorder_close_error_is_not_reported_as_ready(self):
        class BrokenRecorder(FakeRecorder):
            def close(self, _ended): raise OSError('disk write failed')
        result = self.run_it(recorder_factory=BrokenRecorder)
        self.assertEqual(result['status'], 'capture_incomplete')
        self.assertFalse(result['recording_closed'])
        self.assertIn('disk write failed', result['cleanup_errors'][0])

    def test_simulated_mission_orders_ack_phases_and_closes(self):
        events = []
        class MissionOwner(FakeOwner):
            def close(self): events.append('owner_close'); super().close()
        class MissionCamera(FakeCamera):
            def __init__(self, topic): super().__init__(topic); self.counter = 1
            def start(self): events.append('camera_start')
            def receive(self, timeout=0):
                self.counter += 1
                return SimpleNamespace(data=b'x', topic='/camera', frame_id=f'delivered-{self.counter}',
                    source_time_ns=self.counter, source_clock='gz_sim', arrival_utc='2027-01-01T00:00:00Z',
                    provenance='gazebo_transport', width_px=1, height_px=1,
                    step_bytes=1, encoding='mono8')
            def close(self): events.append('camera_close')
        class MissionTelemetry(FakeTelemetry):
            def __init__(self, *_a, **_k): super().__init__(); self.samples = iter((0.0, 0.0, -0.7, -0.7, 0.0))
            def recv(self, timeout=0):
                z = next(self.samples, 0.0)
                sample = SimpleNamespace(position_m=(0.0, 0.0, z), velocity_m_s=(0.0, 0.0, 0.0),
                                         source_time_ms=1)
                return SimpleNamespace(sample=sample)
            def close(self): events.append('telemetry_close')
        class MissionLauncher:
            def __init__(self): self.closed = False
            def start_gcs_heartbeat(self): events.append('gcs_heartbeat_start')
            def wait_valid_heartbeat(self, timeout=10): events.append('heartbeat'); return 'px4_heartbeat_valid'
            def require_recent_gcs_heartbeat(self):
                events.append('gcs_heartbeat_recent'); return {'status': 'recent_local_send', 'age_s': 0.0}
            def send_velocity_setpoint(self, *velocity): events.append(('setpoint', velocity))
            def enter_offboard(self): events.append('offboard_ack'); return 'offboard_requested'
            def wait_reported_offboard(self): events.append('offboard_observed'); return 'offboard_reported'
            def request_land(self): events.append('land_ack'); return 'land_accepted'
            def poll_reported_land(self, timeout=0.01):
                events.append('land_mode_poll')
                return ({'mode': 'auto_land', 'main_mode': 4, 'sub_mode': 6,
                         'received_monotonic_s': time.monotonic()}
                        if events.count('land_mode_poll') >= 2 else None)
            def wait_prearm_readiness(self, position_m, timeout=15):
                events.append('prearm_ready'); return {'position_m': list(position_m), 'estimator_flags': 79}
            def request_landed_state(self, timeout=2): events.append('landed_interval_ack')
            def poll_landed_state(self, **_kwargs):
                events.append('landed_state_poll')
                state = 2 if events.count('landed_state_poll') == 1 else 1
                return {'landed_state': state, 'received_monotonic_s': time.monotonic(), 'age_s': 0.0}
            def arm_simulation(self, *, simulation_opt_in=False, arm=True):
                self.assert_opt_in = simulation_opt_in
                result = 'arm_accepted' if arm else 'disarm_accepted'
                events.append(result); return result
            def close(self): self.closed = True; events.append('launcher_close')
        launcher = MissionLauncher()
        from aerotrace.live_recorder import LiveRecorder
        result = run_native_mission(px4_dir=self.root, calibration_path=self.calibration,
            manifest=manifest(), output_root=self.root / 'mission-out', camera_topic='/camera',
            simulation_opt_in=True, takeoff_height_m=.5, middle_duration_s=.15,
            owner_factory=lambda _path: MissionOwner(_path), camera_factory=MissionCamera,
            telemetry_factory=MissionTelemetry, launcher_factory=lambda: launcher,
            recorder_factory=LiveRecorder,
            monotonic=__import__('time').monotonic, sleep=__import__('time').sleep)
        self.assertEqual(result['status'], 'simulated_mission_complete')
        self.assertEqual(result['arm_ack'], 'arm_accepted')
        self.assertEqual(result['disarm_ack'], 'disarm_accepted')
        transitions = [item['transition'] for item in result['observed_transitions']]
        self.assertIn('px4_on_ground', transitions)
        self.assertIn('px4_auto_land_reported', transitions)
        self.assertGreaterEqual(events.count('landed_state_poll'), 2)
        self.assertTrue(result['manifest_verified'])
        evidence_path = next((self.root / 'mission-out').glob('*/native-mission-evidence.json'))
        persisted = json.loads(evidence_path.read_text())
        self.assertTrue(persisted['manifest_verified'])
        self.assertTrue((Path(result['recording_path']) / 'events.jsonl').is_file())
        self.assertEqual(persisted['status'], 'simulated_mission_complete')
        self.assertTrue(all(row['input_frame_id'].startswith('delivered-') for row in result['decisions']))
        self.assertTrue(all(row['mapped_sim_time_ns'] >= 2 for row in result['decisions']))
        self.assertLess(events.index('offboard_ack'), events.index('arm_accepted'))
        self.assertLess(events.index('prearm_ready'), events.index('arm_accepted'))
        self.assertLess(events.index('landed_interval_ack'), events.index('disarm_accepted'))
        self.assertLess(events.index('land_ack'), events.index('land_mode_poll'))
        self.assertLess(events.index('land_mode_poll'), events.index('landed_state_poll'))
        self.assertTrue(any(e == ('setpoint', (0.0, 0.0, 0.0)) for e in events))
        self.assertLess(events.index('heartbeat'), events.index('gcs_heartbeat_start'))
        self.assertLess(events.index('gcs_heartbeat_recent'), events.index('arm_accepted'))
        self.assertLess(events.index('heartbeat'), next(i for i, e in enumerate(events)
            if isinstance(e, tuple) and e[0] == 'setpoint'))
        takeoff_sends = [i for i, e in enumerate(events)
                         if isinstance(e, tuple) and e[0] == 'setpoint' and e[1][2] != 0.0]
        if takeoff_sends:
            self.assertLess(events.index('arm_accepted'), takeoff_sends[0])
        self.assertLess(events.index('disarm_accepted'), events.index('launcher_close'))
        self.assertLess(events.index('camera_close'), events.index('owner_close'))

    def test_failed_mission_persists_primary_error_and_verification(self):
        class BrokenOwner(FakeOwner):
            def close(self): raise OSError('owned SITL cleanup failed')
        class BrokenCamera(FakeCamera):
            def receive(self, timeout=0): raise OSError('camera disconnected')
        with self.assertRaisesRegex(OSError, 'camera disconnected'):
            run_native_mission(px4_dir=self.root, calibration_path=self.calibration,
                manifest=manifest(), output_root=self.root / 'failed-out', camera_topic='/camera',
                simulation_opt_in=True, owner_factory=lambda path: BrokenOwner(path),
                camera_factory=BrokenCamera, telemetry_factory=FakeTelemetry,
                recorder_factory=self.recorder_factory, launcher_factory=lambda: SimpleNamespace(
                    start_gcs_heartbeat=lambda: None, close=lambda: None))
        recorder = next(item for item in self.events if isinstance(item, FakeRecorder))
        evidence = json.loads((recorder.path / 'native-mission-evidence.json').read_text())
        self.assertTrue(evidence['manifest_verified'])
        self.assertEqual(evidence['status'], 'incomplete')
        self.assertIn('camera disconnected', evidence['primary_error'])
        self.assertTrue(any('owned SITL cleanup failed' in error
                            for error in evidence['cleanup_errors']))

    def test_simulated_mission_rejects_without_opt_in_before_start(self):
        starts = []
        with self.assertRaisesRegex(PermissionError, 'explicit opt-in'):
            run_native_mission(px4_dir=self.root, calibration_path=self.calibration,
                manifest=manifest(), output_root=self.root / 'out', camera_topic='/camera',
                owner_factory=lambda *_: starts.append('started'))
        self.assertEqual(starts, [])


if __name__ == '__main__': unittest.main()
