import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.calibration_import import load_calibration
from aerotrace.gazebo_camera import parse_image
from aerotrace.policy_adapter import invoke
from aerotrace.policy_camera import to_policy_input

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION = json.loads((ROOT / 'tests/fixtures/camera-calibration-synthetic.json').read_text())


def calibrated(width, height):
    value = copy.deepcopy(CALIBRATION)
    value['image'] = {'width_px': width, 'height_px': height}
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'calibration.json'
        path.write_text(json.dumps(value))
        return load_calibration(path)


def frame(encoding, width, height, step, raw, frame_id=None):
    code = {'mono8': 'L_INT8', 'rgb8': 'RGB_INT8', 'bgr8': 'BGR_INT8'}[encoding]
    message = {'width': width, 'height': height, 'step': step, 'pixel_format_type': code,
               'data': base64.b64encode(raw).decode(), 'header': {'stamp': {'sec': 4, 'nsec': 5}, 'data': []}}
    if frame_id:
        message['header']['data'].append({'key': 'frame_id', 'value': frame_id})
    return parse_image(message, topic='/camera', arrival_utc='2027-01-01T00:00:00Z', provenance='synthetic_fixture')


class PolicyCameraTest(unittest.TestCase):
    def test_rgb_bgr_mono_and_padding_known_patterns(self):
        cases = [(frame('rgb8', 1, 1, 3, bytes([10, 20, 30])), bytes([10, 20, 30])),
                 (frame('bgr8', 1, 1, 3, bytes([30, 20, 10])), bytes([10, 20, 30])),
                 (frame('mono8', 2, 2, 3, bytes([7, 8, 99, 9, 10, 99])),
                  bytes([7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 10]))]
        for captured, expected in cases:
            with self.subTest(encoding=captured.encoding):
                result = to_policy_input(captured, calibrated(captured.width_px, captured.height_px), sim_time_ns=42)
                self.assertEqual(result.request['frame']['data'], expected)
                self.assertEqual(result.request['frame']['encoding'], 'rgb8')
                self.assertEqual(result.lineage['source_encoding'], captured.encoding)
                self.assertEqual(result.lineage['source_time_ns'], 4_000_000_005)
                self.assertEqual(result.lineage['sim_time_ns'], 42)

    def test_policy_contract_and_calibration_lineage(self):
        captured = frame('rgb8', 1, 1, 3, b'\x01\x02\x03', 'native-frame-7')
        imported = calibrated(1, 1)
        result = to_policy_input(captured, imported, sim_time_ns=8)
        manifest = {'version': 1, 'name': 'fixture', 'model_version': '1', 'inputs': ['camera'],
                    'update_rate_hz': 10, 'dependencies': [], 'privileged_simulator_state': False}
        response = {'version': 1, 'velocity_ned_m_s': {'x': 0, 'y': 0, 'z': 0}, 'diagnostics': {}}
        self.assertEqual(invoke(lambda request: response, manifest, result.request, {'x': 1, 'y': 1, 'z': 1}), response)
        self.assertEqual(result.lineage['capture_id'], captured.frame_id)
        self.assertEqual(result.lineage['calibration_sha256'], imported['source_sha256'])
        self.assertEqual(result.calibration['intrinsics']['fx_px'], 320)

    def test_requires_mapped_time_and_matching_calibration(self):
        captured = frame('rgb8', 1, 1, 3, b'123')
        with self.assertRaises(ValueError):
            to_policy_input(captured, calibrated(1, 1), sim_time_ns=None)
        with self.assertRaises(ValueError):
            to_policy_input(captured, calibrated(2, 1), sim_time_ns=0)


if __name__ == '__main__':
    unittest.main()
