import math
import unittest

from aerotrace.marker_detector import Detection
from aerotrace.visual_correction import correction_from_detection, visual_correction
from test_marker_detector import image


def detection(u, v):
    return Detection((u, v), (0, 0, 0, 0))


class VisualCorrectionTests(unittest.TestCase):
    def test_center_and_direction(self):
        self.assertEqual(correction_from_detection(detection(50, 50), 101, 101).forward_m_s, 0)
        result = correction_from_detection(detection(75, 25), 101, 101)
        self.assertEqual((result.forward_m_s, result.right_m_s, result.status), (-0.25, 0.25, 'tracking'))

    def test_vector_saturation(self):
        result = correction_from_detection(detection(100, 100), 101, 101, gain_m_s_per_normalized_error=2, max_speed_m_s=0.3)
        self.assertAlmostEqual(math.hypot(result.forward_m_s, result.right_m_s), 0.3)
        self.assertAlmostEqual(result.forward_m_s, result.right_m_s)

    def test_detector_integration_and_loss(self):
        self.assertEqual(visual_correction(image(shift=4)).status, 'tracking')
        self.assertEqual(visual_correction(image('absent')).status, 'lost')
        self.assertEqual((visual_correction(image('partial')).forward_m_s, visual_correction(image('partial')).right_m_s), (0, 0))

    def test_invalid_input(self):
        for d, width, gain in [(detection(float('nan'), 2), 101, 1), (detection(101, 2), 101, 1), (None, 1, 1), (None, 101, float('inf')), (None, 101, 0)]:
            with self.subTest(d=d, width=width, gain=gain), self.assertRaises(ValueError):
                correction_from_detection(d, width, 101, gain_m_s_per_normalized_error=gain)


if __name__ == '__main__':
    unittest.main()
