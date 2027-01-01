"""Independent analytical checks for core geometry and trajectory math."""
import math
import unittest

from aerotrace.frame_transform import FrameTransform
from aerotrace.pose_interpolation import PoseSample, interpolate_pose
from aerotrace.projection import project_points
from aerotrace.trajectory_metrics import trajectory_error, trajectory_profile


class NumericalReferenceTests(unittest.TestCase):
    def test_rigid_transform_rotation_translation_and_large_values(self):
        # 90 degree +Z rotation: (x,y,z)->(-y,x,z), then translate in metres.
        transform = FrameTransform('body', 'world', 'body-zero', 'world-zero',
                                   ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
                                   (1e12, -2e12, 3.0))
        self.assertEqual(transform.transform_point((4.0, 3.0, -1.0)),
                         (1e12 - 3.0, -2e12 + 4.0, 2.0))
        self.assertAlmostEqual(transform.transform_point((0, 0, 0))[0], 1e12)
        self.assertEqual(transform.transform_point((1000, 0, 0))[1], -2e12 + 1000)

    def test_bare_numeric_inputs_cannot_self_identify_unit_mismatches(self):
        identity = FrameTransform('a', 'b', 'oa', 'ob',
                                  ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0))
        # If a caller means 1 m but supplies 1000 mm, the API reports 1000 m;
        # only caller metadata or an independently known expected scale detects it.
        self.assertEqual(identity.transform_point((1000, 0, 0)), (1000.0, 0.0, 0.0))

    def test_pinhole_projection_independent_rational_values_and_extremes(self):
        camera = dict(position_world_m=(0, 0, 0), right_world=(1, 0, 0),
                      down_world=(0, 1, 0), forward_world=(0, 0, 1),
                      fx_px=800, fy_px=600, cx_px=320, cy_px=240)
        # x/z=1/4, y/z=-1/2 gives (520, -60) pixels.
        self.assertEqual(project_points([(1, -2, 4)], **camera), [(520.0, -60.0)])
        # Very small positive depth remains mathematically projectable if finite.
        self.assertEqual(project_points([(1e-12, 0, 1e-12)], **camera), [(1120.0, 240.0)])
        with self.assertRaisesRegex(ValueError, 'finite'):
            project_points([(1e308, 0, 1e-308)], **camera)

    def test_pose_linear_fraction_and_quaternion_great_circle(self):
        left = PoseSample(0, (2, -4, 8), (0, 0, 0, 1), 'world', 'segment')
        # 180-degree Z rotation, represented in xyzw order.
        right = PoseSample(400, (10, 4, 0), (0, 0, 1, 0), 'world', 'segment')
        pose = interpolate_pose([left, right], 100, max_sample_age_ns=300)
        self.assertEqual(pose.position_m, (4.0, -2.0, 6.0))
        self.assertAlmostEqual(pose.orientation_xyzw[2], math.sin(math.pi / 8))
        self.assertAlmostEqual(pose.orientation_xyzw[3], math.cos(math.pi / 8))
        # A timestamp supplied in milliseconds instead of nanoseconds is not
        # inferable from integer values; freshness bounds must reject it.
        with self.assertRaisesRegex(ValueError, 'freshness'):
            interpolate_pose([left, right], 100, max_sample_age_ns=1)

    def test_exact_time_error_and_reset_safe_path_references(self):
        result = trajectory_error([(0, (0, 0, 0)), (10, (3, 4, 0)),
                                   (20, (1e150, 0, 0))],
                                  [(0, (0, 0, 0)), (10, (0, 0, 0)),
                                   (20, (0, 0, 0))], frame='world', clock='sim')
        self.assertEqual([row['error_m'] for row in result['samples']], [0, 5, 1e150])
        self.assertEqual(result['max_error_m'], 1e150)
        self.assertAlmostEqual(result['mean_error_m'], (1e150 + 5) / 3)
        self.assertAlmostEqual(result['rmse_m'], math.hypot(5, 1e150) / math.sqrt(3))

        profile = trajectory_profile([
            {'time_ns': 0, 'position_m': (0, 0, 0), 'reset_counters': {'r': 1}},
            {'time_ns': 4, 'position_m': (3, 4, 0), 'reset_counters': {'r': 1}},
            {'time_ns': 9, 'position_m': (100, 100, 0), 'reset_counters': {'r': 2}},
        ], frame='world', clock='sim', reset_counter_fields=['r'])
        self.assertEqual(profile['observed_3d_path_length_m'], 5.0)
        self.assertEqual(profile['reset_boundary_pair_count'], 1)
        self.assertIsNone(profile['axes']['north']['first_to_last_displacement_m'])


if __name__ == '__main__':
    unittest.main()
