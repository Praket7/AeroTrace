"""Fresh-process replay checks for the explicitly synthetic evidence bundle."""
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

from aerotrace.bundle import BundleError
from aerotrace.bundle_replay import BundleReplaySession, open_bundle_replay


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "tests" / "fixtures" / "synthetic_run"
SCRIPT = ROOT / "scripts" / "replay_bundle.py"


class BundleReplayProcessTests(unittest.TestCase):
    def run_replay(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(BUNDLE), "--seek-ns", "0",
             "--seek-ns", "500000000", "--seek-ns", "1000000000",
             "--seek-ns", "0"],
            cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        return json.loads(result.stdout)

    def test_fresh_process_random_seeks_are_repeatable(self):
        first = self.run_replay()
        self.assertEqual(first, self.run_replay())
        self.assertEqual(first["seeks"][0], first["seeks"][3])
        at_start, middle, end = first["seeks"][:3]
        self.assertEqual(at_start["run_id"], "synthetic-fixture-001")
        self.assertEqual([sample["stream"] for sample in at_start["samples"]], ["camera", "pose"])
        self.assertEqual([sample["stream"] for sample in middle["samples"]], ["camera", "pose"])
        self.assertEqual([sample["stream"] for sample in end["samples"]], ["camera", "pose", "pose", "event"])
        self.assertEqual(end["samples"][-1]["payload"]["name"], "touchdown")
        self.assertEqual(first["seeks"][0]["errors"], {})

    def test_session_seek_pause_and_repeat_seek_round_trip(self):
        session = BundleReplaySession(BUNDLE)
        start = session.state()
        middle = session.seek(500_000_000)
        self.assertFalse(middle["playing"])
        self.assertEqual([sample["stream"] for sample in middle["samples"]], ["camera", "pose"])
        session.pause()
        self.assertEqual(session.seek(0), start)
        self.assertEqual(session.seek(500_000_000), middle)

    def test_incompatible_declared_clock_is_rejected(self):
        bundle = {"manifest": {"clock": {"simulation": "Gazebo simulation time, nanoseconds since simulation start",
                                           "simulation_clock_id": "gazebo_sim_time_ns"},
                               "camera": {"path": "frame.bin", "clock": "other_clock",
                                          "source_time_ns": 0}},
                  "artifacts": {"frame.bin": b"frame"}, "records": [], "errors": {}}
        with patch("aerotrace.bundle_replay.replay_bundle", return_value=bundle):
            with self.assertRaisesRegex(BundleError, "camera clock is incompatible"):
                open_bundle_replay("unused")


if __name__ == "__main__":
    unittest.main()
