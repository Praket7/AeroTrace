import copy
import json
import io
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace import gazebo_camera
from aerotrace.gazebo_camera import CameraStream, parse_camera_info, parse_image, read_once
from aerotrace.schema import ValidationError

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
OBSERVED = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/native-observed-schemas.json').read_text())
PROTOBUF = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-protobuf-json.json').read_text())

def parse(message):
    return parse_image(message, topic=FIXTURE['topic'], arrival_utc=FIXTURE['arrival_utc'], provenance=FIXTURE['evidence_type'])

class CameraAdapterTest(unittest.TestCase):
    def test_actual_gazebo_camera_info_json_distortion_k(self):
        message = {
            'width': 640, 'height': 480,
            'header': {'data': [{'key': 'frame_id', 'value': ['camera_link']}]},
            'k': [500, 0, 320, 0, 500, 240, 0, 0, 1],
            'distortion': {'k': [0.1, -0.02, 0.001, -0.001, 0.003]},
        }
        info = parse_camera_info(message, topic='/camera/info',
                                 arrival_utc='2027-01-01T00:00:00Z')
        self.assertEqual(info.distortion, (0.1, -0.02, 0.001, -0.001, 0.003))
        self.assertEqual(info.intrinsic_matrix[0], 500.0)

    def test_stream_retries_delayed_advertisement_and_checks_publisher_type(self):
        valid = subprocess.CompletedProcess([], 0,
            'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        replies = iter([subprocess.CompletedProcess([], 1, '', 'not ready'), valid])
        class Tick:
            value = 0
            def __call__(self): self.value += .01; return self.value
        launched = []
        class Process:
            stdout = io.StringIO('')
            def poll(self): return 0
            def terminate(self): pass
            def wait(self, timeout=None): return 0
            def kill(self): pass
        stream = CameraStream('/camera', run=lambda *a, **k: next(replies),
            popen=lambda *a, **k: launched.append(Process()) or launched[-1],
            monotonic=Tick(), sleep=lambda _: None).start()
        self.assertEqual(len(launched), 1)
        self.assertEqual(stream.stats().status, 'disconnected')  # subscriber ended after successful discovery
        stream.close()
        self.assertEqual(stream.stats().status, 'stopped')

    def test_stream_wrong_type_times_out_and_owner_exit_fails_cleanly(self):
        wrong = subprocess.CompletedProcess([], 0,
            'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.StringMsg\n', '')
        class Tick:
            value = 0
            def __call__(self): self.value += .3; return self.value
        stream = CameraStream('/camera', timeout_s=1, run=lambda *a, **k: wrong,
            monotonic=Tick(), sleep=lambda _: None).start()
        self.assertEqual(stream.stats().status, 'disconnected')
        self.assertIn('gz.msgs.StringMsg', stream.stats().reason)
        stream.close()
        failed = CameraStream('/camera', process_alive=lambda: (_ for _ in ()).throw(RuntimeError('owner exited'))).start()
        self.assertEqual(failed.stats().status, 'disconnected')
        self.assertIn('owner exited', failed.stats().reason)
        failed.close()

    def test_synthetic_frame(self):
        frame = parse(FIXTURE['message'])
        self.assertEqual((frame.encoding, frame.data, frame.source_time_ns), ('rgb8', bytes(range(6)), 12000000345))
        self.assertEqual(frame.provenance, 'synthetic_fixture')
        self.assertEqual(frame.source_clock, 'gazebo_sim_time_ns')
        self.assertEqual(frame.frame_id, '/fixture/camera/image@12000000345')
        self.assertIsNone(frame.coordinate_frame_id)

    def test_sanitized_native_image_schema(self):
        # Metadata and protobuf JSON shape come from the recorded native sample;
        # its image payload was deliberately replaced by six illustrative bytes.
        frame = parse_image(OBSERVED['sanitized_camera_message'],
            topic=OBSERVED['observed_camera_metadata']['topic'],
            arrival_utc='2027-01-01T00:00:00Z', provenance='gazebo_transport')
        self.assertEqual((frame.encoding, frame.data, frame.source_time_ns),
                         ('rgb8', bytes([1, 2, 3, 4, 5, 6]), 7_268_000_000))
        self.assertEqual(frame.coordinate_frame_id, 'x500_mono_cam_0::camera_link::imager')

    def test_stream_reads_sanitized_native_json_shape(self):
        info = subprocess.CompletedProcess([], 0,
            'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        native = OBSERVED['sanitized_camera_message']
        class Process:
            def __init__(self, *args, **kwargs): pass
            stdout = io.StringIO(json.dumps(native) + '\n')
            def poll(self): return 0
            def terminate(self): pass
            def wait(self, timeout=None): return 0
            def kill(self): pass
        stream = CameraStream(OBSERVED['observed_camera_metadata']['topic'], popen=Process,
                              run=lambda *a, **k: info).start()
        deadline = time.monotonic() + 1
        while stream.stats().received < 1 and time.monotonic() < deadline:
            time.sleep(.001)
        frame = stream.receive(timeout=.1)
        self.assertEqual((frame.width_px, frame.height_px, frame.encoding, frame.source_time_ns),
                         (2, 1, 'rgb8', 7_268_000_000))
        self.assertEqual(frame.coordinate_frame_id, 'x500_mono_cam_0::camera_link::imager')
        self.assertEqual(frame.provenance, 'gazebo_transport')
        stream.close()

    def test_protobuf_json_alias_repeated_values_and_stream(self):
        message = PROTOBUF['message']
        frame = parse_image(message, topic=PROTOBUF['topic'], arrival_utc=PROTOBUF['arrival_utc'],
                            provenance=PROTOBUF['evidence_type'])
        self.assertEqual((frame.encoding, frame.data), ('rgb8', bytes([1, 2, 3, 4, 5, 6])))
        self.assertEqual(frame.coordinate_frame_id, 'camera_link')
        self.assertEqual(frame.frame_id, PROTOBUF['topic'] + '@42')

        info = subprocess.CompletedProcess([], 0,
            'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        class Process:
            def __init__(self, *args, **kwargs): self.stdout = io.StringIO(json.dumps(message) + '\n')
            def poll(self): return 0
            def terminate(self): pass
            def wait(self, timeout=None): return 0
            def kill(self): pass
        stream = CameraStream(PROTOBUF['topic'], popen=Process, run=lambda *a, **k: info).start()
        deadline = time.monotonic() + 1
        while stream.stats().received < 1 and time.monotonic() < deadline: time.sleep(.001)
        streamed = stream.receive(timeout=.1)
        self.assertEqual(streamed.data, frame.data)
        self.assertEqual(streamed.coordinate_frame_id, 'camera_link')
        self.assertEqual(streamed.frame_id, PROTOBUF['topic'] + '@sample-1')
        stream.close()

    def test_format_alias_conflicts_and_header_arrays_are_rejected(self):
        message = copy.deepcopy(PROTOBUF['message'])
        message['pixel_format_type'] = 'BGR_INT8'
        with self.assertRaisesRegex(ValidationError, 'conflicting'):
            parse_image(message, topic=PROTOBUF['topic'], arrival_utc=PROTOBUF['arrival_utc'], provenance='synthetic_fixture')
        for value in ([], ['camera_link', 1], ['left', 'right']):
            message = copy.deepcopy(PROTOBUF['message'])
            message['header']['data'][0]['value'] = value
            with self.subTest(value=value), self.assertRaises(ValidationError):
                parse_image(message, topic=PROTOBUF['topic'], arrival_utc=PROTOBUF['arrival_utc'], provenance='synthetic_fixture')

    def test_stream_bounds_serialized_line_and_resynchronizes(self):
        info = subprocess.CompletedProcess([], 0,
            'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        native = json.dumps(OBSERVED['sanitized_camera_message'])
        text = 'x' * 600 + '\n' + native + '\n'
        class TrackingReader(io.StringIO):
            max_read_size = 0
            def readline(self, size=-1):
                self.max_read_size = max(self.max_read_size, size)
                return super().readline(size)
        reader = TrackingReader(text)
        class Process:
            def __init__(self, *args, **kwargs): pass
            stdout = reader
            def poll(self): return 0
            def terminate(self): pass
            def wait(self, timeout=None): return 0
            def kill(self): pass
        with patch.object(gazebo_camera, '_MAX_JSON_CHARS', 256):
            stream = CameraStream(OBSERVED['observed_camera_metadata']['topic'], popen=Process,
                                  run=lambda *a, **k: info).start()
            deadline = time.monotonic() + 1
            while stream.stats().received < 1 and time.monotonic() < deadline:
                time.sleep(.001)
            stats = stream.stats()
            self.assertEqual((stats.received, stats.malformed), (1, 1))
            self.assertIn('size limit', stats.last_malformed_reason)
            self.assertLessEqual(reader.max_read_size, 256 + 1)
            self.assertIsNotNone(stream.receive(timeout=.1))
            stream.close()

    def test_preserves_header_frame_id(self):
        message = copy.deepcopy(FIXTURE['message'])
        message['header']['data'] = [{'key': 'frame_id', 'value': 'camera_frame_42'}]
        self.assertEqual(parse(message).coordinate_frame_id, 'camera_frame_42')
        self.assertEqual(parse(message).frame_id, '/fixture/camera/image@12000000345')

    def test_invalid_images(self):
        for key, value in [('width', True), ('height', 0), ('step', 5), ('data', '!!!'),
                           ('data', 'AA=='), ('pixel_format_type', 'RGBA_INT8'), ('header', {}),
                           ('header', {'stamp': {'sec': '-1'}}), ('header', {'stamp': {'nsec': 1000000000}})]:
            with self.subTest(key=key, value=value):
                message = copy.deepcopy(FIXTURE['message']); message[key] = value
                with self.assertRaises(ValidationError): parse(message)

    @patch('aerotrace.gazebo_camera.subprocess.run')
    def test_read_and_unavailable_states(self, run):
        info = subprocess.CompletedProcess([], 0, 'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        sample = subprocess.CompletedProcess([], 0, json.dumps(FIXTURE['message']), '')
        run.side_effect = [info, sample]
        result = read_once('/camera')
        self.assertEqual(result.status, 'available')
        self.assertEqual(result.frame.provenance, 'gazebo_transport')
        run.side_effect = [info, subprocess.TimeoutExpired('gz', 1)]
        self.assertEqual(read_once('/camera').status, 'unavailable')
        run.side_effect = [info, subprocess.CompletedProcess([], 0, '{}', '')]
        self.assertIsNone(read_once('/camera').frame)
        run.side_effect = None
        run.return_value = subprocess.CompletedProcess([], 0, '', '')
        self.assertEqual(read_once('/camera').status, 'unavailable')
        self.assertEqual(read_once('invalid').status, 'unavailable')

    @patch('aerotrace.gazebo_camera.subprocess.run')
    def test_stream_backpressure_and_disconnect(self, run):
        info = subprocess.CompletedProcess([], 0, 'Publishers [Address, Message Type]:\n  tcp://localhost:1, gz.msgs.Image\n', '')
        run.return_value = info
        class Process:
            def __init__(self, *args, **kwargs):
                self.stdout = io.StringIO(''.join(json.dumps(FIXTURE['message']) + '\n' for _ in range(4)))
            def poll(self): return 0
            def terminate(self): pass
            def wait(self, timeout=None): return 0
            def kill(self): pass
        stream = CameraStream('/camera', capacity=2, popen=Process).start()
        deadline = time.monotonic() + 1
        while stream.stats().received < 4 and time.monotonic() < deadline:
            time.sleep(0.001)
        stats = stream.stats()
        self.assertEqual((stats.received, stats.enqueued, stats.dropped), (4, 2, 2))
        self.assertEqual(stats.status, 'disconnected')
        frames = [stream.receive(), stream.receive()]
        self.assertEqual([f.source_time_ns for f in frames], [12000000345] * 2)
        self.assertEqual(len({f.frame_id for f in frames}), 2)
        self.assertTrue(all(f.coordinate_frame_id is None for f in frames))
        self.assertIsNone(stream.receive(timeout=0))
        stream.close()
        self.assertEqual(stream.stats().status, 'stopped')

    @patch('aerotrace.gazebo_camera.subprocess.run')
    def test_stream_disconnect_before_publisher(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, '', '')
        stream = CameraStream('/camera').start()
        self.assertEqual(stream.stats().status, 'disconnected')
        self.assertIsNone(stream.receive(timeout=0))
