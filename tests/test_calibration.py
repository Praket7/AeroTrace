import json
import math
import unittest
import xml.etree.ElementTree as ET

from scripts.build_calibration import FIXTURE, WORLD, generate


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class CalibrationTests(unittest.TestCase):
    def test_metric_corners_and_generated_square_bounds(self):
        data = json.loads(FIXTURE.read_text())
        self.assertEqual(data['units'], 'm')
        target = data['target']
        corners = target['corners_world_m']
        self.assertEqual(corners, [[-.5, .375, .01], [.5, .375, .01],
                                   [.5, -.375, .01], [-.5, -.375, .01]])
        self.assertEqual(WORLD.read_text(), generate(data))
        models = ET.parse(WORLD).getroot().findall('./world/model')
        squares = [m for m in models if m.get('name').startswith('square_')]
        self.assertEqual(len(squares), target['columns'] * target['rows'])
        bounds = []
        for m in squares:
            x, y, z, *_ = map(float, m.findtext('pose').split())
            sx, sy, sz = map(float, m.findtext('link/visual/geometry/box/size').split())
            self.assertAlmostEqual(z + sz / 2, target['surface_z_m'])
            bounds.append((x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2))
        self.assertAlmostEqual(min(b[0] for b in bounds), corners[0][0])
        self.assertAlmostEqual(max(b[1] for b in bounds), corners[1][0])
        self.assertAlmostEqual(max(b[3] for b in bounds), corners[0][1])
        self.assertAlmostEqual(min(b[2] for b in bounds), corners[2][1])
        self.assertEqual({m.get('name') for m in models} - {m.get('name') for m in squares}, {'origin_x', 'origin_y'})

    def test_camera_basis_and_ordered_ideal_projections(self):
        data = json.loads(FIXTURE.read_text())
        camera = data['camera_model']
        for pose in data['poses']:
            with self.subTest(pose=pose['id']):
                right, down, forward = (pose[k] for k in ('right_world', 'down_world', 'forward_world'))
                for a in (right, down, forward):
                    self.assertAlmostEqual(dot(a, a), 1)
                self.assertAlmostEqual(dot(right, down), 0)
                self.assertAlmostEqual(dot(right, forward), 0)
                self.assertAlmostEqual(dot(down, forward), 0)
                cross = [right[1]*down[2] - right[2]*down[1], right[2]*down[0] - right[0]*down[2], right[0]*down[1] - right[1]*down[0]]
                self.assertEqual(cross, forward)
                for corner, expected in zip(data['target']['corners_world_m'], pose['expected_corners_px']):
                    delta = [x - y for x, y in zip(corner, pose['position_world_m'])]
                    depth = dot(delta, forward)
                    self.assertGreater(depth, 0)
                    u = camera['fx_px'] * dot(delta, right) / depth + camera['cx_px']
                    v = camera['fy_px'] * dot(delta, down) / depth + camera['cy_px']
                    self.assertAlmostEqual(u, expected[0])
                    self.assertAlmostEqual(v, expected[1])
                    self.assertTrue(0 <= u < camera['width_px'] and 0 <= v < camera['height_px'])
                self.assertEqual(len(pose['expected_corners_px']), 4)


if __name__ == '__main__':
    unittest.main()
