"""Analytical fixture checks; no rendered or physical camera is implied."""
import json
import math
from pathlib import Path
import unittest

from scripts.build_scene import MANIFEST

FIXTURE = Path(__file__).resolve().parents[1] / 'scene/fixtures/pad-views.json'


def intersects_box(start, end, box):
    """Segment/AABB slab intersection, excluding segment endpoints."""
    near, far = 0.0, 1.0
    for origin, target, center, size in zip(start, end, box['center_m'], box['size_m']):
        delta = target - origin
        lo, hi = center - size / 2, center + size / 2
        if abs(delta) < 1e-12:
            if not lo <= origin <= hi:
                return False
            continue
        a, b = sorted(((lo - origin) / delta, (hi - origin) / delta))
        near, far = max(near, a), min(far, b)
        if near > far:
            return False
    return far > 0 and near < 1


class PadViewTests(unittest.TestCase):
    def setUp(self):
        self.scene = json.loads(MANIFEST.read_text())
        self.fixture = json.loads(FIXTURE.read_text())
        self.objects = {o['id']: o for o in self.scene['objects']}
        self.pad = self.objects[self.fixture['pad_id']]
        self.surface = self.pad['center_m'][2] + self.pad['size_m'][2] / 2

    def test_pad_marking_dimensions_and_asymmetry(self):
        self.assertEqual(self.pad['center_m'][:2], [8, 0])
        self.assertEqual(self.pad['size_m'][:2], [2.5, 2.5])
        for name in ('pad_north', 'pad_south', 'pad_east', 'pad_west', 'pad_orientation'):
            mark = self.objects[name]
            for axis in (0, 1):
                self.assertLessEqual(abs(mark['center_m'][axis] - self.pad['center_m'][axis]) + mark['size_m'][axis] / 2, self.pad['size_m'][axis] / 2)
            self.assertGreaterEqual(mark['center_m'][2] - mark['size_m'][2] / 2, self.surface - 1e-12)
            self.assertFalse(mark['collision'])
        mark = self.objects[self.fixture['orientation_mark_id']]
        self.assertEqual(mark['size_m'][:2], [0.2, 0.5])
        self.assertGreater(mark['center_m'][1], self.pad['center_m'][1])
        self.assertFalse(any(o['id'] != mark['id'] and o['center_m'][:2] == [8, -0.7] and o['size_m'][:2] == mark['size_m'][:2] for o in self.objects.values()))

    def test_observer_occlusion_samples(self):
        views = {v['id']: v for v in self.fixture['observer_views']}
        obstacles = [o for o in self.objects.values() if o['collision']]
        # 11x11 points on the pad surface; this is a coverage sample, not pixel visibility.
        points = [[8 + i * 0.25, j * 0.25, self.surface] for i in range(-5, 6) for j in range(-5, 6)]
        counts = {}
        for name, view in views.items():
            counts[name] = sum(not any(intersects_box(view['eye_m'], point, box) for box in obstacles) for point in points)
        self.assertEqual(counts['clear_approach'], len(points))
        self.assertGreater(counts['partially_occluded'], 0)
        self.assertLess(counts['partially_occluded'], len(points))
        wall = self.objects[views['partially_occluded']['occluder_id']]
        self.assertTrue(any(intersects_box(views['partially_occluded']['eye_m'], p, wall) for p in points))

    def test_hypothetical_downward_camera_coverage(self):
        camera = self.fixture['downward_camera_assumption']
        tangent = math.tan(math.radians(camera['horizontal_and_vertical_fov_deg'] / 2))
        def contained(eye, x, y):
            extent = (eye[2] - self.surface) * tangent
            return abs(x - eye[0]) <= extent and abs(y - eye[1]) <= extent
        corners = [(8 + x * 1.25, y * 1.25) for x in (-1, 1) for y in (-1, 1)]
        self.assertTrue(all(contained(camera['start_eye_m'], *p) for p in corners))
        self.assertTrue(all(contained(camera['goal_eye_m'], *p) for p in corners))
        self.assertFalse(all(contained([2, -0.8, 4], *p) for p in corners))

if __name__ == '__main__':
    unittest.main()
