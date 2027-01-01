import json
import math
from pathlib import Path
import unittest

from aerotrace.projection import project_points
from aerotrace.reprojection import reprojection_residuals

ROOT = Path(__file__).resolve().parents[1]


class ReprojectionTests(unittest.TestCase):
    def setUp(self):
        self.target = json.loads((ROOT / 'scene/calibration/target.json').read_text())
        self.model = self.target['camera_model']

    def project(self, pose):
        return project_points(self.target['target']['corners_world_m'],
                              **{k: pose[k] for k in ('position_world_m', 'right_world', 'down_world', 'forward_world')},
                              **{k: self.model[k] for k in ('fx_px', 'fy_px', 'cx_px', 'cy_px')})

    def test_synthetic_corner_residuals_and_tolerance(self):
        predicted = self.project(self.target['poses'][0])
        # Independent, deliberately perturbed observations, not rendered measurements.
        observed = [(240.5, 180.0), (400.0, 180.5), (400.0, 300.0), (240.0, 300.5)]
        result = reprojection_residuals(predicted, observed, tolerance_px=0.5)
        self.assertTrue(result['passed'])
        self.assertAlmostEqual(result['max_error_px'], 0.5)
        self.assertAlmostEqual(result['rms_error_px'], math.sqrt(0.75 / 4))
        self.assertAlmostEqual(result['corners'][0]['du_px'], 0.5)
        self.assertAlmostEqual(result['corners'][0]['dv_px'], 0.0)
        self.assertFalse(reprojection_residuals(predicted, observed, tolerance_px=0.49)['passed'])

    def test_orientation_and_rotated_pose(self):
        normal, rotated = self.target['poses']
        observed = normal['expected_corners_px']
        self.assertTrue(reprojection_residuals(self.project(normal), observed, tolerance_px=0.01)['passed'])
        self.assertTrue(reprojection_residuals(self.project(rotated), rotated['expected_corners_px'], tolerance_px=0.01)['passed'])
        # A 180-degree image rotation with unchanged corner identity must fail.
        self.assertFalse(reprojection_residuals(self.project(rotated), observed, tolerance_px=0.5)['passed'])

    def test_invalid_inputs_and_calibration(self):
        for predicted, observed, tolerance in [([], [], 1), ([(0, 0)], [], 1),
                                               ([(0, 0)], [(math.nan, 0)], 1),
                                               ([(0, 0)], [(0, 0, 0)], 1),
                                               ([(0, 0)], [(0, 0)], math.inf),
                                               ([(0, 0)], [(0, 0)], -1)]:
            with self.subTest(observed=observed, tolerance=tolerance), self.assertRaises(ValueError):
                reprojection_residuals(predicted, observed, tolerance_px=tolerance)
        pose = dict(self.target['poses'][0], right_world=[-1, 0, 0])
        with self.assertRaises(ValueError):
            self.project(pose)
        self.model['fx_px'] = 0
        with self.assertRaises(ValueError):
            self.project(self.target['poses'][0])


if __name__ == '__main__':
    unittest.main()
