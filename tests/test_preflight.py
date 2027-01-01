import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PreflightFixtureTests(unittest.TestCase):
    def test_synthetic_fixture_is_accepted_and_labeled(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/preflight.py"), "--fixture", str(ROOT / "fixtures/preflight-synthetic.json")],
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FIXTURE schema", result.stdout)
        self.assertIn("not live evidence", result.stdout)

    def test_live_mode_requires_explicit_topics(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/preflight.py"), "--live"],
            text=True, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BLOCKED live topics", result.stdout)


if __name__ == "__main__":
    unittest.main()
