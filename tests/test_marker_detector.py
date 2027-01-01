import unittest
from aerotrace.gazebo_camera import CameraFrame
from aerotrace.marker_detector import Detection, NoDetection, detect_marker


def image(part='complete', encoding='rgb8', pad=0, shift=0):
    w, h = 120, 100
    channels = 1 if encoding == 'mono8' else 3
    step = w * channels + pad
    pixels = bytearray([40] * (step*h))
    def rect(x0, y0, x1, y1):
        for y in range(y0, y1):
            for x in range(x0+shift, x1+shift):
                i = y*step+x*channels
                pixels[i:i+channels] = bytes([230]*channels)
    if part != 'absent':
        rect(25, 20, 85, 23)
        if part != 'partial':
            rect(25, 77, 85, 80)
        rect(25, 23, 28, 77)
        rect(82, 23, 85, 77)
        rect(52, 27, 58, 40)
    return CameraFrame('/camera', w, h, step, encoding, bytes(pixels), 0, 'synthetic', '2027-01-01T00:00:00Z', 'synthetic_fixture')


class MarkerTests(unittest.TestCase):
    def test_positive_formats_padding_and_translation(self):
        for encoding in ('rgb8', 'bgr8', 'mono8'):
            with self.subTest(encoding=encoding):
                result = detect_marker(image(encoding=encoding, pad=5, shift=4))
                self.assertIsInstance(result, Detection)
                self.assertEqual(result.bounds_px, (29, 20, 88, 79))
                self.assertEqual(result.center_px, (58.5, 49.5))
                self.assertGreater(result.confidence, 0.0)

    def test_partial_and_absent(self):
        self.assertEqual(detect_marker(image('partial')), NoDetection('no_valid_marker'))
        self.assertEqual(detect_marker(image('absent')), NoDetection('no_valid_marker'))

    def test_labeled_synthetic_calibration_cases(self):
        # Clean labeled positives and negatives: confidence is a shape coverage
        # score, not a physical or cross-domain probability.
        labels = [(image(shift=s), True) for s in (-4, 0, 4)] + [
            (image('partial'), False), (image('absent'), False)]
        outcomes = [(detect_marker(frame), label) for frame, label in labels]
        accepted = [(result, label) for result, label in outcomes if isinstance(result, Detection)]
        self.assertEqual(len(accepted), 3)
        self.assertEqual(sum(label for _, label in accepted), 3)
        self.assertTrue(all(0.0 < result.confidence <= 1.0 for result, _ in accepted))
        self.assertTrue(all(isinstance(result, NoDetection) and result.confidence == 0.0
                            for result, label in outcomes if not label))

    def test_invalid_buffer(self):
        from dataclasses import replace
        with self.assertRaises(ValueError):
            detect_marker(replace(image(), data=b''))

if __name__ == '__main__':
    unittest.main()
