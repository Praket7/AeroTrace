import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aerotrace.matched_sitl_runner import paired_plan, run_pair


class MatchedSitlRunnerTests(unittest.TestCase):
    def test_pair_locks_config_and_seed_with_one_delay_change(self):
        plan = paired_plan(41, 250_000_000, {"world": "courtyard", "rate_hz": 20})
        self.assertEqual([row["condition"] for row in plan], ["baseline", "delayed"])
        self.assertEqual({row["seed"] for row in plan}, {41})
        self.assertEqual(plan[0]["fixed_config"], plan[1]["fixed_config"])
        self.assertEqual(plan[0]["fixed_config_sha256"], plan[1]["fixed_config_sha256"])
        self.assertEqual([row["delay_ns"] for row in plan], [0, 250_000_000])

    def test_runs_sequentially_with_explicit_contract_and_persists_report(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "pair"
            calls = []

            def fake(command, *, env, stdout, stderr, check, text):
                calls.append((command, env.copy()))
                stdout.write(env["AEROTRACE_CONDITION"] + "\n")
                return subprocess.CompletedProcess(command, 0)

            report = run_pair(["mission-adapter"], output, 7, 100, {"scenario": "pad"}, runner=fake)
            self.assertEqual([call[1]["AEROTRACE_CONDITION"] for call in calls], ["baseline", "delayed"])
            self.assertEqual([call[1]["AEROTRACE_DELAY_NS"] for call in calls], ["0", "100"])
            self.assertEqual([call[1]["AEROTRACE_SEED"] for call in calls], ["7", "7"])
            self.assertEqual(json.loads((output / "pair.json").read_text()), report)
            self.assertEqual((output / "baseline.log").read_text(), "baseline\n")
            self.assertTrue(all(row["adapter_elapsed_ns"] >= 0 for row in report["runs"]))
            self.assertTrue(all(row["outcome"] is None for row in report["runs"]))
            self.assertTrue(all(row["uncertainty_source"] == "not supplied by adapter" for row in report["runs"]))

    def test_failure_stops_pair_and_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "pair"
            fake = lambda *a, **k: subprocess.CompletedProcess(a[0], 9)
            report = run_pair(["mission"], output, 1, 10, {"x": 1}, runner=fake)
            self.assertEqual(len(report["runs"]), 1)
            self.assertEqual(report["runs"][0]["status"], "failed")
            self.assertEqual(report["runs"][0]["failure_reason"], "adapter exited 9")
            with self.assertRaises(FileExistsError):
                run_pair(["mission"], output, 1, 10, {"x": 1}, runner=fake)

    def test_invalid_seed_and_delay_rejected(self):
        with self.assertRaises(ValueError):
            paired_plan(-1, 10, {"x": 1})
        with self.assertRaises(ValueError):
            paired_plan(1, 0, {"x": 1})


if __name__ == "__main__":
    unittest.main()
