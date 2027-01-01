import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SetupRecipeTests(unittest.TestCase):
    def test_readme_setup_matches_documented_local_evidence_boundary(self):
        readme = (ROOT / "README.md").read_text()
        evidence = (ROOT / "docs/clean-installation.md").read_text()
        self.assertIn("Python 3.10.18", readme)
        self.assertIn("Python 3.11", readme)
        self.assertIn("`npm ci`", readme)
        self.assertIn("`npm run build`", readme)
        self.assertIn("static synthetic build only", evidence)
        self.assertIn("No SITL launch", evidence)

    def test_clean_host_recipe_preinstalls_px4_sim_before_upstream_helper(self):
        recipe = (ROOT / "docs/compatibility.md").read_text()
        self.assertLess(recipe.index("brew install px4-sim"), recipe.index("./Tools/setup/macos.sh --sim-tools"))
        self.assertIn("6ea3539157ca358c70a515878b77077af7d4611d", recipe)
        self.assertIn("make px4_sitl gz_x500_mono_cam", recipe)

    def test_dependency_lock_pins_every_distribution_and_hash(self):
        lock = (ROOT / "locks/px4-v1.16.0-macos-arm64-py310.lock").read_text()
        entries = [line for line in lock.splitlines() if line and not line.startswith("#")]
        package_lines = [line for line in entries if "==" in line]
        self.assertEqual(len(package_lines), 51)
        self.assertTrue(all(re.fullmatch(r"[A-Za-z0-9_.-]+==[^ ]+ \\", line) for line in package_lines))
        self.assertEqual(sum("--hash=sha256:" in line for line in entries), 51)
        self.assertTrue(all(re.fullmatch(r"    --hash=sha256:[0-9a-f]{64}", line) for line in entries if "--hash=" in line))


if __name__ == "__main__":
    unittest.main()
