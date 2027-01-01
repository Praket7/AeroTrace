import json
import tempfile
import unittest
from pathlib import Path

from scripts.motion_capture import build_report


class MotionCaptureTest(unittest.TestCase):
    def test_pairs_frames_measures_intervals_and_marks_unknown_effects(self):
        root = Path(__file__).resolve().parents[1]
        path = json.loads((root / 'scene/motion/reference-path.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            frames = []
            for i, timestamp in enumerate((1_000_000, 34_333_334, 68_000_000)):
                image = temp / f'{i}.png'
                image.write_bytes(b'fixture-png-bytes-' + bytes([i]))
                frames.append({'frame_index': i, 'capture_time_ns': timestamp, 'image_path': str(image)})
            report = build_report(path, frames, temp / 'out')
            self.assertEqual([f['path_time_s'] for f in report['frames']], [0, 1 / 30, 2 / 30])
            self.assertEqual(report['timing']['intervals_ns'], [33_333_334, 33_666_666])
            self.assertEqual(report['timing']['irregular_intervals'], [33_666_666])
            self.assertIn('unsupported', report['effects']['rolling_shutter'])
            self.assertIn('unsupported', report['effects']['exposure'])
            self.assertTrue((temp / 'out/frame-000000.png').is_file())

    def test_rejects_non_increasing_timestamps(self):
        path = json.loads((Path(__file__).resolve().parents[1] / 'scene/motion/reference-path.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            image = temp / 'frame.png'
            image.write_bytes(b'frame')
            captures = [{'frame_index': i, 'capture_time_ns': 5, 'image_path': str(image)} for i in range(2)]
            with self.assertRaisesRegex(ValueError, 'strictly increasing'):
                build_report(path, captures, temp / 'out')


if __name__ == '__main__':
    unittest.main()
