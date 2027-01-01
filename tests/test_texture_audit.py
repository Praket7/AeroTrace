import importlib.util
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('texture_audit', ROOT / 'scripts/texture_audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class TextureAuditTest(unittest.TestCase):
    def test_reference_material_inventory_matches_files_and_scale_records(self):
        manifest = json.loads((ROOT / 'scene/reference-materials/manifest.json').read_text())
        self.assertEqual('CC0', manifest['license'])
        self.assertFalse(manifest['used_by_courtyard_world'])
        for asset in manifest['assets'].values():
            for record in asset['maps'].values():
                path = ROOT / 'scene/reference-materials' / record['file']
                self.assertEqual(record['bytes'], path.stat().st_size)
                self.assertEqual(record['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
                with Image.open(path) as image:
                    self.assertEqual(record['dimensions_px'], list(image.size))
                self.assertEqual(2, len(record['reference_repeat_m']))
                self.assertTrue(all(value > 0 for value in record['reference_repeat_m']))
        generated = manifest['generated']['courtyard_weathering.jpg']
        generated_path = ROOT / 'scene/reference-materials' / 'courtyard_weathering.jpg'
        self.assertEqual(generated['sha256'], hashlib.sha256(generated_path.read_bytes()).hexdigest())
        with Image.open(generated_path) as image:
            self.assertEqual(generated['dimensions_px'], list(image.size))
        self.assertIsNone(generated['reference_repeat_m'])

    def test_ground_and_facade_axes_are_in_metres(self):
        ground = audit.uv(np.array([[-16, -15, 0], [-15, -15, 0], [-16, -14, 0]]), [-16, -15, 0], [1, 0, 0], [0, 1, 0])
        facade = audit.uv(np.array([[-6, 6, 0], [-5, 6, 0], [-6, 6, 1]]), [-6, 6, 0], [1, 0, 0], [0, 0, 1])
        np.testing.assert_allclose(ground, [[0, 0], [1, 0], [0, 1]])
        np.testing.assert_allclose(facade, ground)

    def test_fixture_projection_is_not_blank(self):
        path = ROOT / 'scene/material-swatches/concrete-base-color.png'
        image = audit.project([8, -7, 1.5], [8, 0, 0], [-16, -15, 0], [1, 0, 0], [0, 1, 0], [36, 30], path)
        self.assertEqual(image.size, (800, 450))
        pixels = np.asarray(image)
        self.assertGreater(np.count_nonzero(np.any(pixels != [35, 42, 48], axis=2)), 50000)

if __name__ == '__main__':
    unittest.main()
