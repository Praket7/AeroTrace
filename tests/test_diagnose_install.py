import contextlib
import importlib.util
import io
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("diagnose_install", ROOT / "scripts/diagnose_install.py")
diagnose_install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnose_install)


class InstallDiagnosticTests(unittest.TestCase):
    def test_reports_core_versions_and_optional_missing_tools(self):
        output = io.StringIO()
        with patch.object(diagnose_install.platform, "python_version", return_value=diagnose_install.ENVIRONMENT["python"]), \
             patch.object(diagnose_install.sys, "version_info", SimpleNamespace(releaselevel="final")), \
             patch.object(diagnose_install, "command_version", return_value=None), \
             patch.object(diagnose_install.importlib.util, "find_spec", return_value=None), \
             contextlib.redirect_stdout(output):
            result = diagnose_install.main()
        self.assertEqual(result, 1)
        self.assertIn("PASS Python", output.getvalue())
        self.assertIn("FAIL node: unavailable", output.getvalue())
        self.assertIn("OPTIONAL ULog decoder: not installed", output.getvalue())
        self.assertIn("OPTIONAL native tool gz: not installed", output.getvalue())

    def test_matching_core_versions_pass_even_when_optional_tools_are_absent(self):
        versions = iter(("v" + diagnose_install.PACKAGE["engines"]["node"],
                         diagnose_install.PACKAGE["engines"]["npm"]))
        output = io.StringIO()
        with patch.object(diagnose_install.platform, "python_version", return_value=diagnose_install.ENVIRONMENT["python"]), \
             patch.object(diagnose_install.sys, "version_info", SimpleNamespace(releaselevel="final")), \
             patch.object(diagnose_install, "command_version", side_effect=lambda *_: next(versions, None)), \
             patch.object(diagnose_install.importlib.util, "find_spec", return_value=None), \
             contextlib.redirect_stdout(output):
            result = diagnose_install.main()
        self.assertEqual(result, 0)
        self.assertIn("OPTIONAL Pillow image decoder: not installed", output.getvalue())


if __name__ == "__main__":
    unittest.main()
