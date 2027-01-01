import json
from pathlib import Path
import unittest

from aerotrace.projection import project_calibrated_points, project_points

ROOT = Path(__file__).resolve().parents[1]


class ProjectionTests(unittest.TestCase):
    def test_calibrated_distortion_against_independent_analytic_case(self):
        calibration = {
            'image': {'width_px': 640, 'height_px': 480},
            'intrinsics': {'fx_px': 100, 'fy_px': 200, 'cx_px': 50, 'cy_px': 40},
            'distortion': {'model': 'opencv_brown_conrady_5',
                           'coefficients': [0.1, 0, 0.01, -0.02, 0]},
        }
        actual = project_calibrated_points(
            [(0.5, 0.25, 1)], calibration=calibration, position_world_m=(0, 0, 0),
            right_world=(1, 0, 0), down_world=(0, 1, 0), forward_world=(0, 0, 1),
            image_size_px=(640, 480))
        # Hand-derived normalized point: r2=.3125, xd=.501875, yd=.2571875.
        self.assertAlmostEqual(actual[0][0], 100.1875)
        self.assertAlmostEqual(actual[0][1], 91.4375)

    def test_calibrated_projection_resolution_and_zero_distortion(self):
        calibration = {
            'image': {'width_px': 640, 'height_px': 480},
            'intrinsics': {'fx_px': 100, 'fy_px': 200, 'cx_px': 50, 'cy_px': 40},
            'distortion': {'model': 'opencv_brown_conrady_5', 'coefficients': [0, 0, 0, 0, 0]},
        }
        kwargs = dict(calibration=calibration, position_world_m=(0, 0, 0),
                      right_world=(1, 0, 0), down_world=(0, 1, 0), forward_world=(0, 0, 1))
        self.assertEqual(project_calibrated_points([(0.5, 0.25, 1)], **kwargs), [(100, 90)])
        with self.assertRaisesRegex(ValueError, 'resolution'):
            project_calibrated_points([(0.5, 0.25, 1)], image_size_px=(320, 240), **kwargs)

    def setUp(self):
        scene = json.loads((ROOT / 'scene/manifests/courtyard.json').read_text())
        pad = next(o for o in scene['objects'] if o['id'] == 'pad')
        x, y, z = pad['center_m']
        sx, sy, sz = pad['size_m']
        self.corners = [(x-sx/2, y+sy/2, z+sz/2), (x+sx/2, y+sy/2, z+sz/2),
                        (x+sx/2, y-sy/2, z+sz/2), (x-sx/2, y-sy/2, z+sz/2)]
        self.camera = dict(position_world_m=(8, 0, 5.02), right_world=(1, 0, 0),
                           down_world=(0, -1, 0), forward_world=(0, 0, -1),
                           fx_px=320, fy_px=400, cx_px=320, cy_px=240)

    def test_authored_pad_overhead_and_rotated_translated_camera(self):
        self.assertEqual(self.corners, [(6.75, 1.25, .02), (9.25, 1.25, .02),
                                        (9.25, -1.25, .02), (6.75, -1.25, .02)])
        expected = [(240, 140), (400, 140), (400, 340), (240, 340)]
        for actual, ref in zip(project_points(self.corners, **self.camera), expected):
            for a, b in zip(actual, ref): self.assertAlmostEqual(a, b)
        self.camera.update(position_world_m=(7, 1, 5.02), right_world=(0, 1, 0),
                           down_world=(1, 0, 0))
        expected = [(336, 220), (336, 420), (176, 420), (176, 220)]
        for actual, ref in zip(project_points(self.corners, **self.camera), expected):
            for a, b in zip(actual, ref): self.assertAlmostEqual(a, b)

    def test_perspective_depth_and_outside_image(self):
        self.camera.update(position_world_m=(0, 0, 0), right_world=(1, 0, 0),
                           down_world=(0, 1, 0), forward_world=(0, 0, 1))
        self.assertEqual(project_points([(1, 1, 2), (1, 1, 4), (10, 0, 1)], **self.camera),
                         [(480, 440), (400, 340), (3520, 240)])

    def test_rejects_invalid_geometry_and_intrinsics(self):
        for point in [(8, 0, 5.02), (8, 0, 6), (float('nan'), 0, 0)]:
            with self.subTest(point=point), self.assertRaises(ValueError):
                project_points([point], **self.camera)
        for change in ({'fx_px': 0}, {'cy_px': float('inf')}, {'right_world': (2, 0, 0)},
                       {'forward_world': (0, 0, 1)}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                project_points(self.corners, **(self.camera | change))


if __name__ == '__main__':
    unittest.main()
