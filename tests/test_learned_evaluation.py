import hashlib
from pathlib import Path
import tempfile
import unittest

from aerotrace.learned_evaluation import evaluate


class LearnedEvaluationTest(unittest.TestCase):
    def test_comparison_and_model_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adapter = root / 'adapter.py'
            adapter.write_text("def predict(model, request):\n return {'version': 1, 'velocity_ned_m_s': {'x': model[0] / 100, 'y': 0, 'z': 0}, 'diagnostics': {}}\n")
            model = root / 'model'
            model.write_bytes(b'\x0a')
            request = {'version': 1, 'frame': {'frame_id': 'fixture', 'sim_time_ns': 12,
                       'encoding': 'rgb8', 'width_px': 2, 'height_px': 2, 'data': bytes(12)}}
            result = evaluate(adapter, model, [request])
            self.assertEqual(result['model_sha256'], hashlib.sha256(b'\x0a').hexdigest())
            self.assertEqual(result['samples'][0]['classical_status'], 'lost')
            self.assertEqual(result['samples'][0]['difference_m_s']['x'], 0.1)
            adapter.write_text('def predict(model, request):\n while True: pass\n')
            with self.assertRaises(RuntimeError):
                evaluate(adapter, model, [request], timeout_s=0.1)
            adapter.write_text("def predict(model, request):\n return {'version': 1, 'velocity_ned_m_s': {'x': 2, 'y': 0, 'z': 0}, 'diagnostics': {}}\n")
            with self.assertRaises(ValueError):
                evaluate(adapter, model, [request])
