import copy
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace.gazebo_camera import parse_image, read_once
from aerotrace.schema import ValidationError

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())

def parse(message):
    return parse_image(message, topic=FIXTURE['topic'], arrival_utc=FIXTURE['arrival_utc'], provenance=FIXTURE['evidence_type'])

class CameraAdapterTest(unittest.TestCase):
    def test_synthetic_frame(self):
        frame = parse(FIXTURE['message'])
        self.assertEqual((frame.encoding, frame.data, frame.source_time_ns), ('rgb8', bytes(range(6)), 12000000345))
        self.assertEqual(frame.provenance, 'synthetic_fixture')
        self.assertEqual(frame.source_clock, 'gazebo_header_unverified')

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
