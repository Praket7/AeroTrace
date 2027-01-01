import json
from pathlib import Path
import tempfile
import unittest

from aerotrace.detector_evaluation import evaluate


ROOT = Path(__file__).resolve().parents[1]


class DetectorEvaluationTests(unittest.TestCase):
    def test_separate_manifests_select_threshold_and_report_each_failure(self):
        report = evaluate(ROOT / 'fixtures/detector/calibration.json', ROOT / 'fixtures/detector/held-out.json')
        self.assertEqual(report['selected_threshold'], 160)
        self.assertTrue(set(report['calibration_sequence_ids']).isdisjoint(report['held_out_sequence_ids']))
        self.assertEqual(report['held_out']['failures'], 0)
        self.assertEqual(report['held_out']['true_positive'], 1)
        self.assertEqual(len(report['held_out']['samples']), 3)
        self.assertTrue(all('failure' in sample and 'detector_status' in sample for sample in report['held_out']['samples']))

    def test_rejects_overlapping_sequence_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            held = json.loads((ROOT / 'fixtures/detector/held-out.json').read_text())
            held['sequences'][0]['sequence_id'] = 'cal-clean-positive'
            path = Path(directory) / 'held.json'
            path.write_text(json.dumps(held))
            with self.assertRaisesRegex(ValueError, 'overlap'):
                evaluate(ROOT / 'fixtures/detector/calibration.json', path)

    def test_rejects_duplicate_sequence_ids_inside_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            calibration = json.loads((ROOT / 'fixtures/detector/calibration.json').read_text())
            calibration['sequences'][1]['sequence_id'] = calibration['sequences'][0]['sequence_id']
            path = Path(directory) / 'cal.json'
            path.write_text(json.dumps(calibration))
            with self.assertRaisesRegex(ValueError, 'duplicate sequence_id'):
                evaluate(path, ROOT / 'fixtures/detector/held-out.json')


if __name__ == '__main__':
    unittest.main()
