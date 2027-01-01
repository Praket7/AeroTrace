import json
import unittest
from pathlib import Path


class SurfaceWearTests(unittest.TestCase):
    def test_wear_is_visual_and_stays_on_contact_surfaces(self):
        root = Path(__file__).resolve().parents[1]
        data = json.loads((root / 'scene/manifests/courtyard.json').read_text())
        objects = {o['id']: o for o in data['objects']}
        pairs = {'wear_pad_south_1': 'pad_south', 'wear_pad_south_2': 'pad_south',
                 'wear_pad_west_1': 'pad_west', 'wear_threshold_1': 'door_threshold',
                 'wear_threshold_2': 'door_threshold'}
        for name, parent in pairs.items():
            wear, surface = objects[name], objects[parent]
            self.assertFalse(wear['collision'])
            for axis in (0, 1):
                self.assertLessEqual(abs(wear['center_m'][axis] - surface['center_m'][axis]) + wear['size_m'][axis] / 2, surface['size_m'][axis] / 2 + 1e-9)
            self.assertGreater(wear['center_m'][2] - wear['size_m'][2] / 2, surface['center_m'][2] + surface['size_m'][2] / 2)
        self.assertFalse(any(o['id'].startswith('wear_') and o['id'] not in pairs for o in data['objects']))


if __name__ == '__main__':
    unittest.main()
