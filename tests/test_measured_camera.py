import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from scripts.evaluate_camera import evaluate


class CameraEvaluationTests(unittest.TestCase):
    def test_synthetic_image_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            image = np.full((480, 640), 127, np.uint8)
            for y in range(6):
                for x in range(7):
                    image[90+y*50:90+(y+1)*50, 145+x*50:145+(x+1)*50] = 255 if (x+y)%2 else 0
            cv2.imwrite(str(base / 'board.png'), image)
            calibration = json.loads(Path('tests/fixtures/camera-calibration-synthetic.json').read_text())
            calibration['distortion']['coefficients'] = [0, 0, 0, 0, 0]
            (base / 'calibration.json').write_text(json.dumps(calibration))
            config = {'calibration_file': 'calibration.json', 'inner_corners': [6, 5], 'square_size_m': .025,
                      'corner_uncertainty_px': .2, 'data_kind': 'synthetic',
                      'held_out_images': ['board.png']}
            report = evaluate(config, base)
            self.assertEqual(report['data_kind'], 'synthetic')
            self.assertEqual(len(report['calibration']['source_sha256']), 64)
            self.assertEqual(len(report['images'][0]['residuals_uv_px']), 30)
            self.assertLess(report['images'][0]['rms_px'], .01)
            calibration['image']['width_px'] = 1
            (base / 'calibration.json').write_text(json.dumps(calibration))
            with self.assertRaises(ValueError):
                evaluate(config, base)
            calibration['image']['width_px'] = 640
            (base / 'calibration.json').write_text(json.dumps(calibration))
            config['corner_uncertainty_px'] = 0
            with self.assertRaises(ValueError):
                evaluate(config, base)


if __name__ == '__main__':
    unittest.main()
