import copy
import json
import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from scripts.build_scene import MANIFEST, OUTPUT, generate, validate

class SceneTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(MANIFEST.read_text())
        self.objects = {o['id']: o for o in self.data['objects']}

    def test_provenance_rejects_unknown_license_and_asset(self):
        for change in ('license', 'asset'):
            data = copy.deepcopy(self.data)
            if change == 'license': data['assets'][0]['license'] = 'unknown'
            else: data['objects'][0]['asset'] = 'missing'
            with self.assertRaises(ValueError): validate(data)

    def test_scale_and_pad_orientation(self):
        self.assertEqual(self.objects['ground']['size_m'], [80, 60, .2])
        self.assertEqual(self.objects['building']['size_m'], [12, 8, 4])
        self.assertEqual(self.objects['pad']['size_m'][:2], [2.5, 2.5])
        self.assertGreater(self.objects['pad_orientation']['center_m'][1], 0)
        self.assertAlmostEqual(self.objects['ground']['center_m'][2] + self.objects['ground']['size_m'][2] / 2, 0)

    def test_generated_world_has_identical_visual_collision_bounds(self):
        self.assertEqual(OUTPUT.read_text(), generate(self.data))
        root = ET.parse(OUTPUT).getroot()
        models = {m.attrib['name']: m for m in root.findall('./world/model')}
        self.assertEqual(set(models), set(self.objects))
        for name, obj in self.objects.items():
            model = models[name]
            self.assertEqual([float(v) for v in model.findtext('pose').split()[:3]], obj['center_m'])
            visual = model.find('./link/visual/geometry/box/size').text
            collision = model.find('./link/collision/geometry/box/size')
            self.assertEqual(collision is not None, obj['collision'])
            if collision is not None: self.assertEqual(visual, collision.text)

    def test_view_directions_and_downward_pad(self):
        validate(self.data)
        views = {v['id']: v for v in self.data['views']}
        self.assertEqual(views['downward_pad']['target_m'], [8, 0, 0])
        eye = views['downward_pad']['eye_m']
        self.assertEqual(eye[:2], [8, 0])
        # A 90-degree square field of view at 3 m includes every pad corner.
        self.assertLess(math.hypot(1.25, 1.25), eye[2] * math.tan(math.radians(45)))

if __name__ == '__main__': unittest.main()
