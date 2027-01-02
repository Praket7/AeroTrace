import unittest

from aerotrace.frame_transform import (FrameTransform, ned_to_enu,
                                       world_enu_to_px4_local_ned)


class FrameTransformTests(unittest.TestCase):
    def test_ned_to_enu_independent_basis_vectors(self):
        conversion = ned_to_enu("ekf-origin-17")
        self.assertEqual(conversion.transform_point((1, 0, 0)), (0, 1, 0))  # north -> north
        self.assertEqual(conversion.transform_point((0, 1, 0)), (1, 0, 0))  # east -> east
        self.assertEqual(conversion.transform_point((0, 0, 1)), (0, 0, -1))  # down -> -up
        self.assertEqual(conversion.transform_point((2, 3, -4)), (3, 2, 4))

    def test_scene_origin_and_rotation_compose(self):
        ned_enu = ned_to_enu("origin-A")
        # Independent scene fixture: scene origin is (10, 20, 3) m in ENU;
        # scene axes are ENU rotated +90 degrees about +Z.
        scene_from_enu = FrameTransform(
            "world_enu", "scene", "origin-A", "scene-origin",
            ((0, -1, 0), (1, 0, 0), (0, 0, 1)), (20, -10, -3))
        composed = ned_enu.then(scene_from_enu)
        self.assertEqual(composed.transform_point((0, 0, 0)), (20, -10, -3))
        self.assertEqual(composed.transform_point((1, 0, 0)), (19, -10, -3))
        self.assertEqual(composed.transform_point((0, 1, 0)), (20, -9, -3))
        self.assertEqual(composed.transform_point((0, 0, -2)), (20, -10, -1))

    def test_rejects_mismatched_origins_and_reflections(self):
        first = ned_to_enu("origin-A")
        wrong_origin = FrameTransform("world_enu", "scene", "origin-B", "scene-origin",
                                      ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0))
        with self.assertRaisesRegex(ValueError, "origins"):
            first.then(wrong_origin)
        with self.assertRaisesRegex(ValueError, "right-handedness"):
            FrameTransform("a", "b", "oa", "ob",
                           ((1, 0, 0), (0, 1, 0), (0, 0, -1)), (0, 0, 0))
        with self.assertRaisesRegex(ValueError, "source_handedness"):
            FrameTransform("a", "b", "oa", "ob",
                           ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0),
                           source_handedness="left-handed")

    def test_explicit_world_enu_to_px4_ned_registration(self):
        transform = world_enu_to_px4_local_ned(world_origin_id='gazebo-origin-A',
            px4_origin_id='ekf-origin-B',
            rotation_ned_from_enu=((0, 1, 0), (1, 0, 0), (0, 0, -1)),
            translation_ned_m=(10, 20, -3))
        self.assertEqual(transform.transform_point((1, 2, 4)), (12, 21, -7))
        self.assertEqual(transform.source_origin, 'gazebo-origin-A')
        self.assertEqual(transform.target_origin, 'ekf-origin-B')


if __name__ == "__main__":
    unittest.main()
