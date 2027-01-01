import copy
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from scripts.validate_scene import ROOT, validate


class SceneValidationTests(unittest.TestCase):
    def setUp(self):
        self.scene = json.loads((ROOT / 'scene/manifests/courtyard.json').read_text())

    def test_canonical_scene_reports_missing_clipping(self):
        errors, warnings = validate(self.scene, ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), len(self.scene['views']))
        self.assertTrue(all('clipping was not checked' in w for w in warnings))

    def test_actionable_manifest_errors(self):
        scene = copy.deepcopy(self.scene)
        scene['units'] = 'cm'
        scene['assets'][0]['outputs'].append('missing.obj')
        scene['objects'][0]['size_m'][0] = -1
        scene['views'][0]['clip_m'] = [1, 2]
        errors, _ = validate(scene, ROOT)
        for expected in ('units:', 'missing asset output', 'positive size_m', 'target depth'):
            self.assertTrue(any(expected in e for e in errors), errors)

    def test_collision_bounds_mismatch(self):
        scene = copy.deepcopy(self.scene)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'world.sdf'
            path.write_text('<sdf><world><model name="box"><pose>0 0 0 0 0 0</pose><link><visual><geometry><box><size>1 1 1</size></box></geometry></visual><collision><geometry><box><size>2 1 1</size></box></geometry></collision></link></model></world></sdf>')
            scene['assets'][0]['outputs'] = ['world.sdf']
            scene['objects'] = [dict(scene['objects'][0], id='box', center_m=[0, 0, 0], size_m=[1, 1, 1])]
            errors, _ = validate(scene, root)
            self.assertTrue(any('collision bounds differ' in e for e in errors), errors)

    def test_malformed_asset_reference_reports_error(self):
        scene = copy.deepcopy(self.scene)
        scene['objects'][0]['asset'] = []
        errors, _ = validate(scene, ROOT)
        self.assertTrue(any('asset/visual_ref' in e for e in errors), errors)

    def test_cli_invalid_json_exits_with_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'invalid.json'
            path.write_text('{')
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/validate_scene.py'), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('ERROR manifest:', result.stdout)

    def test_valid_clipping_and_invalid_planes(self):
        scene = copy.deepcopy(self.scene)
        scene['views'] = [dict(scene['views'][0], clip_m=[0.1, 100])]
        self.assertEqual(validate(scene, ROOT), ([], []))
        scene['views'][0]['clip_m'] = [0, 100]
        self.assertTrue(any('0 < near < far' in e for e in validate(scene, ROOT)[0]))


if __name__ == '__main__': unittest.main()
