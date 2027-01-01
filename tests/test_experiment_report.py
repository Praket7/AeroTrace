import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from scripts.experiment_report import paired_report

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / 'tests/fixtures/synthetic_run'
SCRIPT = ROOT / 'scripts/experiment_report.py'


class ReportTests(unittest.TestCase):
    def test_paired_plots_link_points_and_preserve_missing_values(self):
        pair = {'pair_id': 'pair-1'}
        pair['baseline'] = {'run_id': 'base-1', 'evidence': '#base-1',
                            'trajectory_error_m': 0.4, 'policy_latency_ms': None, 'outcome': 'success'}
        pair['treatment'] = {'run_id': 'treat-1', 'evidence': '#treat-1',
                             'trajectory_error_m': 0.8, 'policy_latency_ms': 12.5, 'outcome': None}
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'paired.json', Path(tmp) / 'paired.html'
            source.write_text(json.dumps({'schema_version': 2, 'comparison_mode': 'closed_loop_intervention', 'pairs': [pair]}))
            subprocess.run([sys.executable, str(SCRIPT), str(BUNDLE), str(output),
                            '--paired-json', str(source)], check=True)
            text = output.read_text()
        self.assertIn('Trajectory error (m)', text)
        self.assertIn('Policy latency (ms)', text)
        self.assertIn('Mission outcome', text)
        self.assertIn('href="#base-1"', text)
        self.assertIn('href="#treat-1"', text)
        self.assertIn('id="base-1"', text)
        self.assertIn('Missing values are omitted, not imputed', text)
        self.assertIn('does not establish causation', text)
        self.assertEqual(text.count('<circle '), 4)

    def test_paired_report_rejects_unsafe_evidence_without_output(self):
        pair = {'pair_id': 'pair-1'}
        for role, run in (('baseline', 'base'), ('treatment', 'treat')):
            pair[role] = {'run_id': run, 'evidence': 'javascript:alert(1)',
                          'trajectory_error_m': 0, 'policy_latency_ms': 1, 'outcome': 'success'}
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'paired.json', Path(tmp) / 'report.html'
            source.write_text(json.dumps({'schema_version': 2, 'comparison_mode': 'closed_loop_intervention', 'pairs': [pair]}))
            result = subprocess.run([sys.executable, str(SCRIPT), str(BUNDLE), str(output),
                                     '--paired-json', str(source)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_frozen_input_mode_rejects_mission_outcomes(self):
        pair = {'pair_id': 'frozen-1'}
        pair['baseline'] = {'run_id': 'base', 'evidence': '#base', 'trajectory_error_m': 0.2,
                            'policy_latency_ms': None, 'outcome': 'success'}
        pair['treatment'] = {'run_id': 'replay', 'evidence': '#replay', 'trajectory_error_m': 0.3,
                             'policy_latency_ms': None, 'outcome': None}
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'paired.json', Path(tmp) / 'report.html'
            source.write_text(json.dumps({'schema_version': 2, 'comparison_mode': 'frozen_input_replay', 'pairs': [pair]}))
            result = subprocess.run([sys.executable, str(SCRIPT), str(BUNDLE), str(output),
                                     '--paired-json', str(source)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'frozen-input replay cannot declare mission outcomes', result.stderr)
            self.assertFalse(output.exists())

    def test_frozen_input_mode_is_explicit_and_limited_to_output_differences(self):
        pair = {'pair_id': 'frozen-1'}
        for role, run in (('baseline', 'base'), ('treatment', 'replay')):
            pair[role] = {'run_id': run, 'evidence': '#' + run, 'trajectory_error_m': None,
                          'policy_latency_ms': None, 'outcome': None}
        html = paired_report({'schema_version': 2, 'comparison_mode': 'frozen_input_replay', 'pairs': [pair]})
        self.assertIn('Frozen-input replay', html)
        self.assertIn('cannot establish mission intervention effects', html)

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
