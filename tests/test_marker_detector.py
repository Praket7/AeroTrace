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
            for x in range(max(0, x0+shift), min(w, x1+shift)):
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


def regression_corpus():
    """Rights-cleared, deterministic adversarial cases authored from pixels."""
    # These cases pin known detector limits as well as supported inputs. They
    # are intentionally not photographs or samples from a flight dataset.
    yield 'complete_center', image(), 'detection'
    yield 'partial_outline', image('partial'), 'no_valid_marker'
    yield 'empty_frame', image('absent'), 'no_valid_marker'
    yield 'row_padding_and_shift', image(pad=5, shift=4), 'detection'
    yield 'mono8', image(encoding='mono8'), 'detection'
    yield 'border_clipped', image(shift=40), 'no_valid_marker'

    # A bright colored decoy must not count as an all-channel bright marker.
    frame = image('absent')
    data = bytearray(frame.data)
    for y in range(20, 80):
        for x in range(25, 85):
            i = y * frame.step_bytes + x * 3
            data[i:i+3] = bytes((240, 20, 20))
    yield 'saturated_color_decoy', CameraFrame(
        frame.topic, frame.width_px, frame.height_px, frame.step_bytes,
        frame.encoding, bytes(data), frame.source_time_ns, frame.source_clock,
        frame.arrival_utc, frame.provenance, frame.frame_id), 'no_valid_marker'


class MarkerTests(unittest.TestCase):
    def test_deterministic_regression_corpus(self):
        cases = list(regression_corpus())
        self.assertEqual(len(cases), 7)
        for case_id, frame, expected in cases:
            with self.subTest(case_id=case_id):
                result = detect_marker(frame)
                actual = 'detection' if isinstance(result, Detection) else result.reason
                self.assertEqual(actual, expected)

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
