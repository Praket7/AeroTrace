import math
import unittest

from aerotrace.pose_interpolation import PoseSample, interpolate_pose


def pose(time_ns, x, q=(0, 0, 0, 1), segment='boot-0', frame='world'):
    return PoseSample(time_ns, (x, 0, 0), q, frame, segment)


class PoseInterpolationTests(unittest.TestCase):
    def test_linear_position_and_quaternion_midpoint(self):
        samples = [pose(0, 0), pose(100, 10, (0, 0, 1, 0))]
        result = interpolate_pose(samples, 50, max_sample_age_ns=50)
        self.assertEqual(result.position_m, (5.0, 0.0, 0.0))
        self.assertAlmostEqual(result.orientation_xyzw[2], math.sqrt(0.5))
        self.assertAlmostEqual(result.orientation_xyzw[3], math.sqrt(0.5))

    def test_antipodal_quaternions_follow_shortest_path(self):
        # q and -q encode the same orientation; midpoint must not become undefined.
        result = interpolate_pose([pose(0, 0), pose(10, 0, (0, 0, 0, -1))],
                                  5, max_sample_age_ns=5)
        self.assertAlmostEqual(result.orientation_xyzw[3], 1.0)
        self.assertAlmostEqual(sum(value * value for value in result.orientation_xyzw), 1.0)

    def test_exact_sample_and_freshness_boundary(self):
        samples = [pose(0, 0), pose(10, 10)]
        self.assertEqual(interpolate_pose(samples, 0, max_sample_age_ns=0), samples[0])
        self.assertEqual(interpolate_pose(samples, 5, max_sample_age_ns=5).position_m[0], 5.0)
        with self.assertRaisesRegex(ValueError, 'freshness'):
            interpolate_pose(samples, 4, max_sample_age_ns=5)

    def test_rejects_extrapolation_and_reset_crossing(self):
        with self.assertRaisesRegex(ValueError, 'extrapolate'):
            interpolate_pose([pose(10, 1), pose(20, 2)], 9, max_sample_age_ns=100)
        with self.assertRaisesRegex(ValueError, 'reset or segment'):
            interpolate_pose([pose(10, 1, segment='before'), pose(20, 2, segment='after')],
                             15, max_sample_age_ns=10)

    def test_rejects_invalid_order_frame_and_quaternion(self):
        with self.assertRaisesRegex(ValueError, 'strictly increasing'):
            interpolate_pose([pose(10, 1), pose(10, 2)], 10, max_sample_age_ns=1)
        with self.assertRaisesRegex(ValueError, 'different frames'):
            interpolate_pose([pose(0, 0), pose(10, 1, frame='body')], 5, max_sample_age_ns=5)
        with self.assertRaisesRegex(ValueError, 'unit quaternion'):
            interpolate_pose([pose(0, 0, q=(0, 0, 0, 2))], 0, max_sample_age_ns=0)


if __name__ == '__main__':
    unittest.main()
