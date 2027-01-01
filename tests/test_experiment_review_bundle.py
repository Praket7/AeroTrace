import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.experiment_review_bundle import export, verify

ROOT = Path(__file__).resolve().parents[1]


class ReviewBundleTests(unittest.TestCase):
    def setUp(self):
        self.input = {'schema_version': 2, 'comparison_mode': 'closed_loop_intervention', 'pairs': []}
        self.input['pairs'] = [{'pair_id': 'pair-1',
            'baseline': {'run_id': 'base-1', 'evidence': 'https://example.org/base',
                         'trajectory_error_m': 0.4, 'policy_latency_ms': 10, 'outcome': 'failure'},
            'treatment': {'run_id': 'treat-1', 'evidence': 'https://example.org/treat',
                          'trajectory_error_m': 0.2, 'policy_latency_ms': 8, 'outcome': 'success'}}]

    def test_export_and_independent_process_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, bundle = Path(tmp) / 'paired.json', Path(tmp) / 'review'
            source.write_text(json.dumps(self.input), encoding='utf-8')
            export(source, bundle)
            manifest = verify(bundle)
            self.assertEqual(manifest['source_links'], ['https://example.org/base', 'https://example.org/treat'])
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/experiment_review_bundle.py'),
                                     'verify', str(bundle)], capture_output=True, text=True, check=True)
            self.assertIn('verified 2 artifacts', result.stdout)

    def test_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, bundle = Path(tmp) / 'paired.json', Path(tmp) / 'review'
            source.write_text(json.dumps(self.input), encoding='utf-8')
            export(source, bundle)
            (bundle / 'report.html').write_text('changed', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                verify(bundle)


if __name__ == '__main__':
    unittest.main()
