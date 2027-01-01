import json
from pathlib import Path
import subprocess
import sys
import unittest


class BaselineFixtureTests(unittest.TestCase):
    def test_reproducible_sequence_and_loss(self):
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output([sys.executable, str(root / 'scripts/baseline_fixture.py')], text=True)
        result = json.loads(output)
        self.assertEqual(result, json.loads((root / 'fixtures/baseline_mission/result.json').read_text()))
        self.assertEqual(result['outcome'], 'mission_not_evaluated_no_vehicle_or_position')
        samples = result['samples']
        self.assertEqual([sample['status'] for sample in samples], ['tracking', 'tracking', 'tracking', 'lost'])
        self.assertEqual([sample['marker_center_px'] for sample in samples], [[69.5, 49.5], [62.5, 49.5], [59.5, 49.5], None])
        self.assertGreater(samples[0]['right_m_s'], samples[1]['right_m_s'])
        self.assertGreater(samples[1]['right_m_s'], samples[2]['right_m_s'])
        self.assertEqual((samples[-1]['forward_m_s'], samples[-1]['right_m_s']), (0, 0))


if __name__ == '__main__':
    unittest.main()
