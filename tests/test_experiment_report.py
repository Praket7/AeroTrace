import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / 'tests/fixtures/synthetic_run'
SCRIPT = ROOT / 'scripts/experiment_report.py'


class ReportTests(unittest.TestCase):
    def test_regeneration_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / 'a.html', Path(tmp) / 'b.html'
            for output in (first, second):
                subprocess.run([sys.executable, str(SCRIPT), str(BUNDLE), str(output)], check=True)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            text = first.read_text()
            for expected in ('synthetic-fixture-001', 'hand-authored', 'world ENU',
                             'synthetic_sim', '<td>5</td>', '<td>0</td>',
                             'no baseline/treatment comparison', 'touchdown'):
                self.assertIn(expected, text)

    def test_corrupt_bundle_is_rejected_without_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / 'bundle'
            shutil.copytree(BUNDLE, bundle)
            (bundle / 'telemetry.jsonl').write_text('corrupt\n')
            output = Path(tmp) / 'report.html'
            result = subprocess.run([sys.executable, str(SCRIPT), str(bundle), str(output)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'SHA-256 mismatch', result.stderr)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
