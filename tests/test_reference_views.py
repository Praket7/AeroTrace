"""Reference view contract checks; these do not validate rendered images."""
import copy
import json
import unittest

from scripts.validate_reference_views import MANIFEST, SCENE, validate


class ReferenceViewTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(MANIFEST.read_text())
        self.scene = json.loads(SCENE.read_text())

    def test_all_authored_references_resolve(self):
        self.assertEqual(validate(self.manifest, self.scene), [])

    def test_missing_and_duplicate_references_fail(self):
        self.manifest['views'][0]['view_id'] = 'missing'
        self.assertTrue(validate(self.manifest, self.scene))
        self.manifest['views'].append(copy.deepcopy(self.manifest['views'][1]))
        self.assertTrue(any('duplicate' in e for e in validate(self.manifest, self.scene)))

    def test_degenerate_camera_and_invalid_settings_fail(self):
        self.manifest['views'][3]['up_world'] = [0, 0, 1]
        self.manifest['renderer_settings']['near_clip_m'] = -1
        errors = validate(self.manifest, self.scene)
        self.assertTrue(any('parallel' in e for e in errors))
        self.assertTrue(any('clipping' in e for e in errors))

    def test_scene_mismatch_and_nonfinite_values_fail(self):
        self.scene['scene_id'] = 'other'
        self.scene['views'][0]['eye_m'][0] = float('nan')
        errors = validate(self.manifest, self.scene)
        self.assertTrue(any('scene ID' in e for e in errors))
        self.assertTrue(any('invalid eye' in e for e in errors))


if __name__ == '__main__':
    unittest.main()
