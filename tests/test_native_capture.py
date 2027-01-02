import unittest
import json
import tempfile
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from types import SimpleNamespace
from unittest.mock import patch

from aerotrace.native_capture import NativeCaptureSession
from aerotrace.native_workstation import NativeWorkstation
from aerotrace.gazebo_camera import CameraStream, parse_camera_info
from aerotrace.schema import ValidationError
from aerotrace.live_recorder import LiveRecorder, recover
from aerotrace.recording_lifecycle import inspect
from test_run_manifest import example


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
        disconnected = self.session.status()['camera']
        self.assertEqual(disconnected['status'], 'disconnected')
        self.assertIn('configured topic', disconnected['recovery'])
        self.assertIn('loopback UDP port', self.session.status()['telemetry']['recovery'])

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

    def test_camera_info_is_nonblocking_and_preserves_matching_metadata(self):
        info_source = FakeCamera()
        info = SimpleNamespace(topic='/camera/info', width_px=1280, height_px=960,
            frame_id='x500_mono_cam_0::camera_link::imager',
            intrinsic_matrix=(539.93633, 0, 640, 0, 539.93637, 480, 0, 0, 1),
            distortion=(0, 0, 0, 0, 0), arrival_utc='2027-01-02T00:00:00Z', provenance='gazebo_transport')
        info_source.frame = info
        self.camera.topic = '/camera/image'
        self.session.camera_info = info_source
        self.session._latest_camera_info = None
        image = SimpleNamespace(data=b'123', topic='/camera/image', frame_id='f1', coordinate_frame_id=info.frame_id,
            source_time_ns=1, source_clock='gazebo_sim_time_ns', arrival_utc='2027-01-02T00:00:00Z',
            provenance='gazebo_transport', width_px=1280, height_px=960, step_bytes=3840, encoding='rgb8')
        self.camera.frame = image
        self.session.poll()
        snapshot = self.session.workstation_snapshot()
        self.assertEqual(snapshot['camera_info']['k'][0], 539.93633)
        self.assertEqual(snapshot['camera_info']['image_topic'], image.topic)
        self.now += 1.1
        self.assertEqual(self.session.status()['camera_info']['status'], 'stale')

    def test_camera_info_parser_rejects_invalid_intrinsics_and_frame(self):
        message = {'width': 1280, 'height': 960, 'k': [539.93633, 0, 640, 0, 539.93637, 480, 0, 0, 1],
                   'distortion': {'k': [0, 0, 0, 0, 0]},
                   'header': {'data': [{'key': 'frame_id', 'value': ['x500_mono_cam_0::camera_link::imager']}]}}
        parsed = parse_camera_info(message, topic='/camera/info', arrival_utc='2027-01-02T00:00:00Z')
        self.assertEqual(parsed.intrinsic_matrix[0], 539.93633)
        self.assertEqual(parsed.frame_id, 'x500_mono_cam_0::camera_link::imager')
        message['k'][0] = float('nan')
        with self.assertRaises(ValidationError):
            parse_camera_info(message, topic='/camera/info', arrival_utc='2027-01-02T00:00:00Z')

    def test_loopback_endpoint_serves_snapshot(self):
        server = NativeWorkstation(self.session, port=0).start()
        try:
            for entrypoint in ('/', '/index.html'):
                with urlopen(f'http://127.0.0.1:{server.address[1]}{entrypoint}') as response:
                    page = response.read().decode()
                self.assertIn('native-workstation.mjs?native=enabled', page)
                self.assertIn('<base href="/web/">', page)
                self.assertEqual(page.count('native-workstation.mjs?native=enabled'), 1)
            self.assertIn('<base href="/web/">', page)
            for path in ('/web/styles.css', '/web/studio.mjs',
                         '/node_modules/three/build/three.module.js',
                         '/fixtures/policy-camera-delivered.json',
                         '/scene/manifests/courtyard.json'):
                with urlopen(f'http://127.0.0.1:{server.address[1]}{path}') as response:
                    self.assertEqual(response.status, 200, path)
                    self.assertTrue(response.read(), path)
            with urlopen(f'http://127.0.0.1:{server.address[1]}/api/native') as response:
                body = json.load(response)
            self.assertEqual(body['source'], 'native_transport')
            self.assertEqual(body['policy_input']['status'], 'unavailable')
            for path in ('/AGENTS.md', '/aerotrace/native_workstation.py', '/package.json'):
                with self.assertRaises(HTTPError):
                    urlopen(f'http://127.0.0.1:{server.address[1]}{path}')
        finally:
            server.close()

    def test_native_workstation_remains_loopback_only(self):
        with self.assertRaisesRegex(ValueError, 'loopback'):
            NativeWorkstation(self.session, host='0.0.0.0', port=0)

    def test_native_workstation_requires_validated_public_build(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(RuntimeError, 'run npm run build first'):
                NativeWorkstation(self.session, port=0, public_root=root)

    @patch('aerotrace.gazebo_camera.subprocess.run')
    def test_unavailable_topic_is_reported_and_capture_cleanup_is_safe(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, '', 'topic unavailable')
        with tempfile.TemporaryDirectory() as root:
            recorder = LiveRecorder(root, example(), '2027-01-01T00:00:01Z')
            camera = CameraStream('/missing/image')
            telemetry = FakeTelemetry()
            session = NativeCaptureSession(camera, telemetry, recorder).start()
            try:
                state = session.poll()
                self.assertEqual(state['camera']['status'], 'disconnected')
                self.assertIn('configured topic', state['camera']['recovery'])
            finally:
                session.close()
                recorder.close('2027-01-01T00:00:02Z')
            self.assertEqual(inspect(recorder.path)['status'], 'complete')
            self.assertEqual(camera.stats().status, 'stopped')

    def test_child_process_crash_recovers_native_recording_actionably(self):
        with tempfile.TemporaryDirectory() as root:
            code = "import os,sys\nfrom aerotrace.live_recorder import LiveRecorder\nfrom test_run_manifest import example\nr=LiveRecorder(sys.argv[1],example(),'2027-01-01T00:00:01Z')\nr.record_policy(timestamp_utc='2027-01-01T00:00:02Z',request={'fixture':1},response={'ok':True})\nr.queue.join()\nos._exit(9)\n"
            child = subprocess.run([sys.executable, '-c', code, root], check=False)
            self.assertEqual(child.returncode, 9)
            path = Path(root) / example()['run_id']
            self.assertEqual(inspect(path)['status'], 'incomplete')
            recover(path, '2027-01-01T00:00:03Z')
            status = json.loads((path / 'recording-status.json').read_text())
            self.assertEqual(status['status'], 'interrupted')
            self.assertIn('observed_utc', status)
            self.assertIn('start a new run', status['recovery_action'])


if __name__ == '__main__':
    unittest.main()
