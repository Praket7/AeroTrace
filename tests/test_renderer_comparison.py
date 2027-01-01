import unittest

from aerotrace.renderer_comparison import compare_frames


def sample(**overrides):
    value = dict(scene_hash='synthetic-scene', frame='ENU metres',
                 pose=[0, 0, 1, 0, 0, 0, 1], intrinsics=[2, 2, 1, 1],
                 width=2, height=1, color_space='sRGB', clock='simulation',
                 capture_ns=100, pixels=bytes([0, 10, 20, 30, 40, 50]))
    value.update(overrides)
    return value


class RendererComparisonTests(unittest.TestCase):
    def test_synthetic_differences_and_offset(self):
        result = compare_frames(sample(), sample(capture_ns=125, pixels=bytes([0, 11, 18, 30, 40, 53])))
        self.assertEqual(result['capture_offset_ns'], 25)
        self.assertEqual(result['mean_absolute_channel_difference'], 1)
        self.assertEqual(result['max_absolute_channel_difference'], 3)
        self.assertEqual(result['changed_channel_count'], 3)

    def test_unmatched_and_invalid_samples_rejected(self):
        for change in (dict(pose=[1, 0, 1, 0, 0, 0, 1]), dict(clock='other'),
                       dict(intrinsics=[2, 2, 0, 1]), dict(color_space='linear'),
                       dict(pixels=b''), dict(capture_ns=None), dict(pose=[float('nan')] * 7)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare_frames(sample(), sample(**change))


if __name__ == '__main__':
    unittest.main()
