import unittest
from dataclasses import replace

from aerotrace.sitl_visual_controller import SITLVisualController
from test_marker_detector import image


class SITLVisualControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = SITLVisualController(mode='sitl', max_frame_age_ns=100)

    def test_fresh_detection_yields_bounded_proposal(self):
        frame = replace(image(shift=4), source_time_ns=100)
        result = self.controller.update(frame, now_ns=150)
        self.assertEqual(result.status, 'tracking')
        self.assertEqual(result.frame_stamp_ns, 100)
        self.assertLessEqual((result.forward_m_s ** 2 + result.right_m_s ** 2) ** .5, .5)

    def test_missed_detection_is_zero_velocity_fallback(self):
        frame = replace(image('absent'), source_time_ns=100)
        result = self.controller.update(frame, now_ns=100)
        self.assertEqual((result.forward_m_s, result.right_m_s, result.status), (0, 0, 'lost'))

    def test_saturation_remains_bounded(self):
        controller = SITLVisualController(mode='sitl', gain_m_s_per_normalized_error=2,
                                          max_speed_m_s=.2)
        frame = replace(image(shift=4), source_time_ns=100)
        result = controller.update(frame, now_ns=100)
        self.assertLessEqual((result.forward_m_s ** 2 + result.right_m_s ** 2) ** .5, .2)

    def test_stale_and_malformed_frames_fall_back_to_zero(self):
        stale = self.controller.update(replace(image(), source_time_ns=1), now_ns=102)
        malformed = self.controller.update(replace(image(), data=b'', source_time_ns=100), now_ns=100)
        for result, status in ((stale, 'stale'), (malformed, 'invalid_frame')):
            self.assertEqual((result.forward_m_s, result.right_m_s, result.status), (0, 0, status))

    def test_only_sitl_mode_and_valid_clock_are_accepted(self):
        with self.assertRaises(ValueError):
            SITLVisualController(mode='live')
        with self.assertRaises(ValueError):
            self.controller.update(image(), now_ns=-1)


if __name__ == '__main__':
    unittest.main()
