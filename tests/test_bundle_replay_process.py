"""Fresh-process replay checks for the explicitly synthetic evidence bundle."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
