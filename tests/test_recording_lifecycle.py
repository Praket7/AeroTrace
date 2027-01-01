import tempfile
import unittest
from pathlib import Path

from aerotrace.recording_lifecycle import LifecycleError, inspect, recover_interrupted, start, stop
from test_run_manifest import example


class RecordingLifecycleTests(unittest.TestCase):
    def test_start_stop_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            path = start(root, example(), "2027-01-01T00:00:01Z")
            manifest = (path / "manifest.json").read_bytes()
            self.assertEqual(inspect(path)["status"], "incomplete")
            with self.assertRaises(FileExistsError):
                start(root, example(), "2027-01-01T00:00:02Z")
            stop(path, "2027-01-01T00:00:03Z")
            self.assertEqual(inspect(path), {"status": "complete", "started_utc": "2027-01-01T00:00:01Z", "ended_utc": "2027-01-01T00:00:03Z"})
            with self.assertRaises(LifecycleError):
                recover_interrupted(path, "2027-01-01T00:00:04Z")
            self.assertEqual((path / "manifest.json").read_bytes(), manifest)

    def test_interrupted_recovery_and_new_run(self):
        with tempfile.TemporaryDirectory() as root:
            first = start(root, example(), "2027-01-01T00:00:01Z")
            (first / "partial-data").write_bytes(b"preserve")
            self.assertEqual(inspect(first)["status"], "incomplete")
            recover_interrupted(first, "2027-01-01T00:05:00Z")
            self.assertEqual(inspect(first)["status"], "interrupted")
            self.assertEqual((first / "partial-data").read_bytes(), b"preserve")
            with self.assertRaises(LifecycleError):
                stop(first, "2027-01-01T00:06:00Z")
            other = example()
            other["run_id"] = "synthetic-002"
            second = start(root, other, "2027-01-01T00:06:00Z")
            self.assertEqual(inspect(second)["status"], "incomplete")
            self.assertEqual(inspect(first)["status"], "interrupted")

    def test_partial_initialization_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as root:
            partial = Path(root) / "partial"
            partial.mkdir()
            self.assertEqual(inspect(partial)["status"], "incomplete")
            with self.assertRaises(LifecycleError):
                recover_interrupted(partial, "2027-01-01T00:00:00Z")
            data = example()
            data["run_id"] = "../escape"
            with self.assertRaises(LifecycleError):
                start(root, data, "2027-01-01T00:00:00Z")
            path = start(root, example(), "2027-01-01T00:01:00Z")
            for timestamp in ("invalid", "2027-01-01T00:00:00Z"):
                with self.assertRaises(LifecycleError):
                    stop(path, timestamp)
            self.assertEqual(inspect(path)["status"], "incomplete")
