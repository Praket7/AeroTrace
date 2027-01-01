import copy
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace.gazebo_topics import discover, parse_listing, parse_publishers, probe, validate_odometry
from aerotrace.schema import ValidationError

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures/gazebo-camera-synthetic.json").read_text())
ODOMETRY = {"pose": {"pose": {"position": {"x": 1.0, "y": -2.0, "z": 0.5},
                              "orientation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}}}}


class GazeboTopicDiscoveryTest(unittest.TestCase):
    def test_listing_requires_well_formed_unique_absolute_names(self):
        self.assertEqual(parse_listing("/camera\n/odom\n"), ("/camera", "/odom"))
        for output in ("", "camera", "/camera\n/camera", "/bad name"):
            with self.subTest(output=output), self.assertRaises(ValidationError):
                parse_listing(output)

    def test_publisher_type_parser_and_multiple_publishers(self):
        info = ("Publishers [Address, Message Type]:\n  tcp://a, gz.msgs.Image\n"
                "  tcp://b, gz.msgs.Image\nSubscribers [Address, Message Type]:\n")
        self.assertEqual(parse_publishers(info), ("gz.msgs.Image",))
        for malformed in ("", "Publishers [Address, Message Type]:\n  broken"):
            with self.subTest(malformed=malformed), self.assertRaises(ValidationError):
                parse_publishers(malformed)

    @patch("aerotrace.gazebo_topics.subprocess.run")
    def test_discovery_reports_real_listing_names_and_types(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, "/camera\n/odom\n", ""),
            subprocess.CompletedProcess([], 0, "Publishers [Address, Message Type]:\n  tcp://a, gz.msgs.Image\n", ""),
            subprocess.CompletedProcess([], 0, "Publishers [Address, Message Type]:\n  tcp://b, gz.msgs.Odometry\n", ""),
        ]
        found = discover()
        self.assertEqual([(x.name, x.message_types, x.status) for x in found], [
            ("/camera", ("gz.msgs.Image",), "supported"),
            ("/odom", ("gz.msgs.Odometry",), "supported")])

    def test_pose_validation_rejects_malformed_or_nonunit_orientation(self):
        self.assertIs(validate_odometry(ODOMETRY), ODOMETRY)
        for bad in ({}, {"pose": {"pose": {"position": {}, "orientation": {}}}}):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                validate_odometry(bad)
        bad = copy.deepcopy(ODOMETRY)
        bad["pose"]["pose"]["orientation"]["w"] = 0.0
        with self.assertRaises(ValidationError):
            validate_odometry(bad)

    @patch("aerotrace.gazebo_topics.subprocess.run")
    def test_opt_in_probe_validates_camera_and_pose_samples(self, run):
        image_info = "Publishers [Address, Message Type]:\n  tcp://a, gz.msgs.Image\n"
        odom_info = "Publishers [Address, Message Type]:\n  tcp://b, gz.msgs.Odometry\n"
        run.side_effect = [subprocess.CompletedProcess([], 0, "/camera\n/odom\n", ""),
                           subprocess.CompletedProcess([], 0, image_info, ""),
                           subprocess.CompletedProcess([], 0, odom_info, ""),
                           subprocess.CompletedProcess([], 0, json.dumps(FIXTURE["message"]), ""),
                           subprocess.CompletedProcess([], 0, json.dumps(ODOMETRY), "")]
        result = probe("/camera", "/odom")
        self.assertEqual(result[0]["encoding"], "rgb8")
        self.assertTrue(result[1]["pose_valid"])

    @patch("aerotrace.gazebo_topics.subprocess.run")
    def test_probe_rejects_missing_duplicate_wrong_type_and_malformed_sample(self, run):
        listing = subprocess.CompletedProcess([], 0, "/camera\n/odom\n", "")
        image_info = subprocess.CompletedProcess([], 0,
            "Publishers [Address, Message Type]:\n  tcp://a, gz.msgs.Image\n", "")
        odom_info = subprocess.CompletedProcess([], 0,
            "Publishers [Address, Message Type]:\n  tcp://b, gz.msgs.StringMsg\n", "")
        run.side_effect = [listing, image_info, odom_info]
        with self.assertRaises(ValidationError):
            probe("/camera", "/absent")
        with self.assertRaises(ValidationError):
            probe("/camera", "/camera")
        run.side_effect = [listing, image_info, odom_info]
        with self.assertRaises(ValidationError):
            probe("/camera", "/odom")
        run.side_effect = [listing,
            subprocess.CompletedProcess([], 0, "Publishers [Address, Message Type]:\n  tcp://a, gz.msgs.Image\n", ""),
            subprocess.CompletedProcess([], 0, "Publishers [Address, Message Type]:\n  tcp://b, gz.msgs.Odometry\n", ""),
            subprocess.CompletedProcess([], 0, "not-json", "")]
        with self.assertRaises(ValidationError):
            probe("/camera", "/odom")


if __name__ == "__main__":
    unittest.main()
