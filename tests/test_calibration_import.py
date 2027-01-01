import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from aerotrace.calibration_import import CalibrationError, load_calibration

FIXTURE = Path(__file__).parent / 'fixtures/camera-calibration-synthetic.json'


class CalibrationImportTests(unittest.TestCase):
    def test_fixture_preserves_values_and_source_digest(self):
        result = load_calibration(FIXTURE)
        self.assertEqual(result['calibration'], json.loads(FIXTURE.read_text()))
        self.assertEqual(result['source_sha256'], hashlib.sha256(FIXTURE.read_bytes()).hexdigest())
        self.assertEqual(result['calibration']['distortion']['coefficients'], [0.1, -0.02, 0.001, -0.001, 0.003])

    def test_invalid_and_unsupported_documents(self):
        original = json.loads(FIXTURE.read_text())
        changes = [
            ('schema_version', 2), ('image.width_px', True), ('image.height_px', 0),
            ('intrinsics.fx_px', 0), ('intrinsics.fy_px', float('inf')),
            ('intrinsics.cx_px', '320'), ('distortion.model', 'fisheye'),
            ('distortion.coefficients', [0, 0, 0, 0]),
            ('distortion.coefficients', [0, 0, False, 0, 0]),
            ('provenance.source', ''), ('provenance.calibrated_at', '2027-01-01T00:00:00'),
            ('provenance.calibrated_at', 'invalid'), ('extra', 'unsupported'),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'camera.json'
            for dotted, value in changes:
                with self.subTest(field=dotted, value=value):
                    data = copy.deepcopy(original)
                    parts = dotted.split('.')
                    target = data
                    for part in parts[:-1]:
                        target = target[part]
                    target[parts[-1]] = value
                    path.write_text(json.dumps(data))
                    with self.assertRaises(CalibrationError):
                        load_calibration(path)
            for raw in (b'{', b'\xff', b'{"schema_version":1,"schema_version":1}', b'null'):
                path.write_bytes(raw)
                with self.assertRaises(CalibrationError):
                    load_calibration(path)
            with self.assertRaises(CalibrationError):
                load_calibration(path.parent / 'missing.json')


if __name__ == '__main__':
    unittest.main()
