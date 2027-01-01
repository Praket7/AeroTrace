import tempfile
import unittest
from pathlib import Path
import subprocess
import sys
import json

from aerotrace.recording_lifecycle import LifecycleError, inspect, recover_interrupted, start, stop
from aerotrace.gazebo_camera import CameraFrame
from aerotrace.live_recorder import LiveRecorder, recover
from aerotrace.telemetry import LocalPosition
from test_run_manifest import example


class RecordingLifecycleTests(unittest.TestCase):
    def test_live_sources_are_durable_and_queue_overflow_is_visible(self):
        with tempfile.TemporaryDirectory() as root:
            recorder = LiveRecorder(root, example(), "2027-01-01T00:00:01Z", capacity=8)
            frame = CameraFrame('/camera', 1, 1, 3, 'rgb8', b'abc', 10, 'sim',
                                '2027-01-01T00:00:02Z', 'synthetic_fixture', 'f1')
            sample = LocalPosition(1, 1, 12, 'PX4 boot ms', '2027-01-01T00:00:02Z',
                                   'synthetic_fixture', 'NED', (1., 2., 3.), (0., 0., 0.))
            self.assertTrue(recorder.record_camera(frame))
            self.assertTrue(recorder.record_telemetry(sample))
            self.assertTrue(recorder.record_policy(timestamp_utc='2027-01-01T00:00:03Z',
                                                   request={'frame_id': 'f1'}, response={'action': [0]}))
            recorder.close('2027-01-01T00:00:04Z')
            events = [json.loads(line) for line in (recorder.path / 'events.jsonl').read_text().splitlines()]
            self.assertEqual([event['kind'] for event in events], ['camera', 'telemetry', 'policy'])
            artifact = recorder.path / events[0]['artifact']
            self.assertEqual(artifact.read_bytes(), b'abc')
            self.assertEqual(events[0]['sha256'], __import__('hashlib').sha256(b'abc').hexdigest())
            self.assertTrue((recorder.path / 'recording-status.json').exists())

    def test_process_interruption_preserves_events_and_recovers_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            code = "import os, sys\nfrom aerotrace.live_recorder import LiveRecorder\nfrom test_run_manifest import example\nr = LiveRecorder(sys.argv[1], example(), '2027-01-01T00:00:01Z')\nr.record_policy(timestamp_utc='2027-01-01T00:00:02Z', request={'x': 1}, response={'y': 2})\nr.queue.join()\nos._exit(0)\n"
            subprocess.run([sys.executable, '-c', code, root], check=True)
            path = Path(root) / example()['run_id']
            self.assertEqual(json.loads((path / 'events.jsonl').read_text())['kind'], 'policy')
            recover(path, '2027-01-01T00:01:00Z')
            self.assertEqual(json.loads((path / 'recording-status.json').read_text())['status'], 'interrupted')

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
