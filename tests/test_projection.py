import json
from pathlib import Path
import unittest

from aerotrace.projection import project_points

ROOT = Path(__file__).resolve().parents[1]


class ProjectionTests(unittest.TestCase):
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
