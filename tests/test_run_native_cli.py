import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aerotrace.native_mission import run_native_capture


ROOT = Path(__file__).resolve().parents[1]


def manifest():
    return json.loads((ROOT / 'tests/fixtures/synthetic_run/manifest.json').read_text())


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
    def __init__(self, root, _manifest, _started):
        self.path = Path(root) / 'run'; self.path.mkdir(parents=True)
        self.dropped = 0; self.closed = False
    def record_camera(self, _frame): return True
    def record_telemetry(self, _sample): return True
    def close(self, _ended): self.closed = True


class NativeCliLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.calibration = self.root / 'calibration.json'
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'offset_ns', 'source_clock': 'gz_sim', 'offset_ns': 0},
            'velocity_transform': {'source_origin': 'body_frd', 'target_origin': 'local_ned',
                'rotation': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'translation_m': [0, 0, 0]}}))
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


if __name__ == '__main__': unittest.main()
