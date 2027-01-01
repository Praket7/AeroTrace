import unittest
from types import SimpleNamespace

from aerotrace.native_capture import NativeCaptureSession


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


if __name__ == '__main__':
    unittest.main()
