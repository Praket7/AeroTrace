import copy
import hashlib
import json
import math
from pathlib import Path
import unittest

from scripts.build_scene import generate, generate_browser, validate

ROOT = Path(__file__).resolve().parents[1]


class ServiceYardTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'scene/manifests/service-yard.json').read_text())

    def test_shared_contract_and_generated_outputs(self):
        validate(self.data)
        self.assertEqual(generate(self.data), (ROOT / 'scene/worlds/service-yard.sdf').read_text())
        self.assertEqual(generate_browser(self.data), (ROOT / 'web/public/scenes/service-yard.json').read_text())
        baseline = (ROOT / 'scene/manifests/courtyard.json').read_bytes()
        other = (ROOT / 'scene/manifests/service-yard.json').read_bytes()
        self.assertNotEqual(hashlib.sha256(baseline).digest(), hashlib.sha256(other).digest())
        self.assertNotEqual(self.data['scene_id'], json.loads(baseline)['scene_id'])

    def test_clearance_and_intersection_rejected(self):
        lo, hi = self.data['clearance_fixture']['min_m'], self.data['clearance_fixture']['max_m']
        distances = {}
        for obj in self.data['objects']:
            gaps = [max(a - (c + s / 2), (c - s / 2) - b, 0) for a, b, c, s in zip(lo, hi, obj['center_m'], obj['size_m'])]
            distances[obj['id']] = math.sqrt(sum(g * g for g in gaps))
        self.assertAlmostEqual(min(distances.values()), 2.776)
        changed = copy.deepcopy(self.data)
        changed['objects'].append(dict(changed['objects'][0], id='intruder', center_m=[0, 0, 3], size_m=[1, 1, 1]))
        with self.assertRaisesRegex(ValueError, 'clearance fixture intersects intruder'):
            validate(changed)

    def test_shared_provenance_and_bounds_enforced(self):
        changed = copy.deepcopy(self.data)
        changed['assets'][0]['license'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'provenance'):
            validate(changed)
        changed = copy.deepcopy(self.data)
        changed['objects'][0]['center_m'][0] = 100
        with self.assertRaisesRegex(ValueError, 'outside world bounds'):
            validate(changed)
