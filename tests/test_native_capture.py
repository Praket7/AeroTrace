import unittest
import json
from urllib.request import urlopen
from types import SimpleNamespace

from aerotrace.native_capture import NativeCaptureSession
from aerotrace.native_workstation import NativeWorkstation


class FakeCamera:
    def __init__(self):
        self.frame = None
        self.state = 'connected'
        self.started = False

    def start(self):
        self.started = True

    def receive(self, timeout=None):
        value, self.frame = self.frame, None
        return value

    def stats(self):
        return SimpleNamespace(status=self.state, reason=None)

    def close(self):
        self.state = 'stopped'


class FakeTelemetry:
    def __init__(self):
        self.sample = None

    def recv(self, timeout=None):
        value, self.sample = self.sample, None
        return SimpleNamespace(sample=value)


class FakeRecorder:
    def __init__(self):
        self.frames = []
        self.samples = []

    def record_camera(self, frame):
        self.frames.append(frame)
        return True

    def record_telemetry(self, sample):
        self.samples.append(sample)
        return True


class NativeCaptureTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.camera = FakeCamera()
        self.telemetry = FakeTelemetry()
        self.recorder = FakeRecorder()
        self.session = NativeCaptureSession(self.camera, self.telemetry, self.recorder,
                                            stale_after_s=1.0,
                                            monotonic=lambda: self.now).start()

    def test_received_observations_are_forwarded_and_freshness_expires(self):
        frame, sample = object(), object()
        self.camera.frame, self.telemetry.sample = frame, sample
        state = self.session.poll()
        self.assertEqual(self.recorder.frames, [frame])
        self.assertEqual(self.recorder.samples, [sample])
        self.assertEqual(state['camera']['status'], 'live')
        self.assertEqual(state['telemetry']['status'], 'live')
        self.now += 1.01
        state = self.session.status()
        self.assertEqual(state['camera']['status'], 'stale')
        self.assertEqual(state['telemetry']['status'], 'stale')
        self.assertEqual(state['clock_mapping'], 'unavailable')
        self.assertFalse(state['policy_input_verified'])

    def test_missing_and_disconnected_streams_are_explicit(self):
        state = self.session.poll()
        self.assertEqual(state['camera']['status'], 'waiting')
        self.assertEqual(state['telemetry']['status'], 'waiting')
        self.camera.state = 'disconnected'
        self.assertEqual(self.session.status()['camera']['status'], 'disconnected')

    def test_workstation_snapshot_preserves_separate_native_clocks(self):
        frame = SimpleNamespace(data=b'\x01\x02\x03', topic='/camera', frame_id='f1',
                                source_time_ns=123, source_clock='gazebo_header_unverified',
                                arrival_utc='2027-01-01T00:00:00Z', provenance='gazebo_transport',
                                width_px=1, height_px=1, step_bytes=3, encoding='rgb8')
        sample = SimpleNamespace(source_system=1, source_component=1, source_time_ms=7,
                                 source_clock='px4_boot_ms', arrival_utc='2027-01-01T00:00:01Z',
                                 provenance='mavlink_transport', frame='local_ned_m',
                                 position_m=(1, 2, 3), velocity_m_s=(4, 5, 6))
        self.camera.frame, self.telemetry.sample = frame, sample
        self.session.poll()
        snapshot = self.session.workstation_snapshot()
        self.assertEqual(snapshot['camera']['source_clock'], 'gazebo_header_unverified')
        self.assertEqual(snapshot['telemetry']['source_clock'], 'px4_boot_ms')
        self.assertTrue(snapshot['camera']['recorder_accepted'])
        self.assertTrue(snapshot['telemetry']['recorder_accepted'])
        self.assertEqual(snapshot['clock_mapping'], 'unavailable')
        self.assertEqual(snapshot['policy_input']['status'], 'unavailable')
        cached = self.session.workstation_snapshot(after_camera_generation=snapshot['camera_generation'])
        self.assertNotIn('camera', cached)
        self.assertEqual(cached['camera_status']['status'], 'live')

    def test_loopback_endpoint_serves_snapshot(self):
        server = NativeWorkstation(self.session, port=0).start()
        try:
            with urlopen(f'http://127.0.0.1:{server.address[1]}/api/native') as response:
                body = json.load(response)
            self.assertEqual(body['source'], 'native_transport')
            self.assertEqual(body['policy_input']['status'], 'unavailable')
        finally:
            server.close()


if __name__ == '__main__':
    unittest.main()
