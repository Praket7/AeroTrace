import hashlib
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / 'scene/material-swatches'


class MaterialSwatchesTest(unittest.TestCase):
    def test_channels_and_hashes(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        self.assertEqual(set(manifest['materials']), {'concrete', 'painted-steel', 'bare-metal', 'asphalt'})
        for name, material in manifest['materials'].items():
            self.assertEqual(material['metalness'], 1.0 if name == 'bare-metal' else 0.0)
            self.assertEqual(material['texture_repeat_m'], [1.0, 1.0])
            for channel, info in material['maps'].items():
                path = ROOT / info['path']
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), info['sha256'])
                with Image.open(path) as image:
                    self.assertEqual(image.size, (128, 128))
                    self.assertEqual(image.mode, 'L' if channel == 'roughness' else 'RGB')
                    if channel == 'normal':
                        normal = np.asarray(image).astype(float) / 255 * 2 - 1
                        self.assertGreater(normal[:, :, 2].min(), .85)
                        self.assertLess(np.abs(np.linalg.norm(normal, axis=2) - 1).max(), .02)


if __name__ == '__main__': unittest.main()
