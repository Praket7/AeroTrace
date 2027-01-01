import json
import unittest
from pathlib import Path

from aerotrace.gazebo_pose import parse_pose_vector
from aerotrace.gazebo_camera import parse_image
from aerotrace.telemetry import map_local_position


FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures/native-observed-schemas.json").read_text())


class GazeboPoseVectorTests(unittest.TestCase):
    def test_sanitized_observed_camera_and_mavlink_schema_fixtures(self):
        frame = parse_image(FIXTURE["sanitized_camera_message"], topic=FIXTURE["observed_camera_metadata"]["topic"],
                            arrival_utc="2027-01-01T17:24:06Z", provenance="synthetic_fixture")
        self.assertEqual((frame.width_px, frame.height_px, frame.source_time_ns),
                         (2, 1, 7_268_000_000))
        self.assertEqual(frame.coordinate_frame_id, "x500_mono_cam_0::camera_link::imager")
        self.assertEqual(frame.frame_id, "/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image@7268000000")
        raw = FIXTURE["observed_mavlink_local_position_ned"]
        mapped = map_local_position(raw, source_system=1, source_component=1,
                                    arrival_utc="2027-01-01T17:24:06Z", provenance="synthetic_fixture")
        self.assertEqual(mapped.sample.frame, "px4_local_ned")
        self.assertEqual(mapped.sample.source_time_ms, 5716)

    def test_observed_header_only_sample_is_not_a_pose(self):
        sample = FIXTURE["observed_pose_vector_without_payload"]
        with self.assertRaisesRegex(ValueError, "no pose entries"):
            parse_pose_vector({"header": {"stamp": {"sec": 5, "nsec": 0}}, "pose": sample["pose"]},
                              topic=sample["topic"], arrival_utc="2027-01-01T17:24:06Z")

    def test_populated_pose_vector_preserves_source_time_and_units(self):
        sample = {"header": {"stamp": {"sec": "5", "nsec": 123}},
                  "pose": [{"name": "x500", "position": {"x": 1., "y": 2., "z": 3.},
                            "orientation": {"x": 0., "y": 0., "z": 0., "w": 1.}}]}
        pose, = parse_pose_vector(sample, topic="/world/default/pose/info",
                                  arrival_utc="2027-01-01T17:24:06Z")
        self.assertEqual(pose.source_time_ns, 5_000_000_123)
        self.assertEqual(pose.position_m, (1., 2., 3.))
        self.assertEqual(pose.source_clock, "gazebo_pose_vector_header_unaligned")


if __name__ == "__main__":
    unittest.main()
