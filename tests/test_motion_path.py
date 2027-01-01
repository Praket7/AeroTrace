import copy
import json
import unittest
from pathlib import Path
from scripts.motion_path import sample


class MotionPathTest(unittest.TestCase):
    def setUp(self):
        self.path = json.loads((Path(__file__).resolve().parents[1] / 'scene/motion/reference-path.json').read_text())

    def test_samples_include_keyframes_and_endpoints(self):
        frames = list(sample(self.path))
        self.assertEqual(len(frames), 241)
        for index, key in zip((0, 120, 240), self.path['keyframes']):
            self.assertEqual(frames[index]['path_time_s'], key['time_s'])
            self.assertEqual(frames[index]['eye_m'], key['eye_m'])
            self.assertEqual(frames[index]['target_m'], key['target_m'])
        self.assertEqual(frames[60]['eye_m'], [2, -6, 1.75])
        self.assertEqual(frames, list(sample(self.path)))

    def test_invalid_keyframes_rejected(self):
        path = copy.deepcopy(self.path)
        path['keyframes'][1]['time_s'] = 0
        with self.assertRaises(ValueError):
            list(sample(path))
        path = copy.deepcopy(self.path)
        path['keyframes'][0]['target_m'] = path['keyframes'][0]['eye_m']
        with self.assertRaises(ValueError):
            list(sample(path))


if __name__ == '__main__':
    unittest.main()
