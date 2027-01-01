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

class LivePreflightTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("preflight", ROOT / "scripts/preflight.py")
        self.preflight = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.preflight)
        self.camera = '{"width": 2, "height": 1, "step": 2, "data": "AAE="}'
        self.telemetry = '{"pose": {"position": {}, "orientation": {"w": 1}}}'

    def test_python_version_check_and_mismatch_fails_preflight(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        expected = self.preflight.MANIFEST["python"]
        with patch.dict(self.preflight.MANIFEST, {"python": self.preflight.platform.python_version()}):
            self.assertTrue(self.preflight.check_python())
        output = StringIO()
        with patch.dict(self.preflight.MANIFEST, {"python": "0.0.0"}), \
             patch.object(self.preflight, "check_host", return_value=True), \
             patch.object(self.preflight, "check_gazebo", return_value=True), \
             patch.object(self.preflight, "check_px4", return_value=True), \
             patch.object(sys, "argv", ["preflight.py"]), redirect_stdout(output):
            self.assertEqual(self.preflight.main(), 1)
        self.assertIn("FAIL Python:", output.getvalue())
        self.assertIn("expected 0.0.0", output.getvalue())
        self.assertEqual(self.preflight.MANIFEST["python"], expected)

    def test_native_tool_inventory_reports_exact_versions_and_missing_tool_action(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        responses = [(0, "git version 2.55.0"), (0, "GNU Make 3.81"),
                     (0, "cmake version 4.5.1"), (127, "not found"),
                     (0, "Apple clang 21.0.0")]
        output = StringIO()
        with patch.object(self.preflight, "run", side_effect=responses), redirect_stdout(output):
            self.assertFalse(self.preflight.check_build_tools())
        report = output.getvalue()
        self.assertIn("cmake version 4.5.1", report)
        self.assertIn("FAIL build tool ninja", report)
        self.assertIn("brew install px4-sim", report)
        self.assertIn("./Tools/setup/macos.sh --sim-tools", report)

    def test_missing_px4_path_stops_with_specific_blocker(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with redirect_stdout(output):
            self.assertFalse(self.preflight.check_px4("/definitely/missing/PX4-Autopilot"))
        report = output.getvalue()
        self.assertIn("BLOCKED PX4 checkout: Makefile not found", report)
        self.assertNotIn("fatal: cannot change", report)

    def test_gazebo_reports_full_installed_patch_version(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        output = StringIO()
        with patch.object(self.preflight, "run", return_value=(0, "8.16.0")), redirect_stdout(output):
            self.assertTrue(self.preflight.check_gazebo())
        self.assertIn("Gazebo gz-sim: 8.16.0", output.getvalue())

    def test_missing_gazebo_recommends_clean_host_formula_install(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        output = StringIO()
        with patch.object(self.preflight, "run", return_value=(127, "unavailable")), redirect_stdout(output):
            self.assertFalse(self.preflight.check_gazebo())
        report = output.getvalue()
        self.assertIn("brew tap PX4/px4 && brew install px4-sim", report)
        self.assertIn("./Tools/setup/macos.sh --sim-tools", report)

    def run_live(self, camera_type="gz.msgs.Image", telemetry_type="gz.msgs.Odometry",
                 camera_payload=None, telemetry_payload=None):
        from unittest.mock import patch
        responses = [
            (0, "/camera\n/odom", ""),
            (0, f"Publishers [Address, Message Type]:\n  tcp://127.0.0.1:1234, {camera_type}", ""),
        ]
        if camera_type == "gz.msgs.Image":
            responses.append((0, self.camera if camera_payload is None else camera_payload, "diagnostic"))
        responses.append((0, f"Publishers [Address, Message Type]:\n  tcp://127.0.0.1:1234, {telemetry_type}", ""))
        if telemetry_type == "gz.msgs.Odometry":
            responses.append((0, self.telemetry if telemetry_payload is None else telemetry_payload, "diagnostic"))
        with patch.object(self.preflight, "run_stdout", side_effect=responses):
            return self.preflight.check_live("/camera", "/odom")

    def test_valid_distinct_streams(self):
        self.assertTrue(self.run_live())

    def test_wrong_types_rejected(self):
        self.assertFalse(self.run_live(camera_type="gz.msgs.StringMsg"))
        self.assertFalse(self.run_live(telemetry_type="gz.msgs.Image"))

    def test_empty_and_diagnostic_only_output_rejected(self):
        for payload in ("", "No route to host", "{}"):
            with self.subTest(payload=payload):
                self.assertFalse(self.run_live(camera_payload=payload))
                self.assertFalse(self.run_live(telemetry_payload=payload))

    def test_invalid_payloads_rejected(self):
        for payload in ('{"width": 2, "height": 1, "step": 2, "data": "AA=="}',
                        '{"width": 2, "height": 1, "step": 2, "data": "!"}'):
            self.assertFalse(self.run_live(camera_payload=payload))
        self.assertFalse(self.run_live(telemetry_payload='{"pose": {"position": {}, "orientation": {}}}'))

    def test_duplicate_topics_rejected_before_discovery(self):
        from unittest.mock import patch
        with patch.object(self.preflight, "run_stdout") as run:
            self.assertFalse(self.preflight.check_live("/same", "/same"))
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
