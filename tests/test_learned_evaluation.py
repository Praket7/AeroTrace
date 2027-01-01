import hashlib
from pathlib import Path
import tempfile
import unittest

from aerotrace.learned_evaluation import evaluate
from aerotrace.policy_comparison import input_lineage_sha256, validate_comparison_pair


class LearnedEvaluationTest(unittest.TestCase):
    def test_version_capabilities_and_input_lineage_contract(self):
        baseline = {'name': 'baseline', 'kind': 'baseline', 'contract_version': 1,
                    'capabilities': ['camera']}
        candidate = {'name': 'local', 'kind': 'trusted_local', 'contract_version': 1,
                     'capabilities': ['camera']}
        validate_comparison_pair(baseline, candidate)
        with self.assertRaisesRegex(ValueError, 'version'):
            validate_comparison_pair(baseline, dict(candidate, contract_version=2))
        with self.assertRaisesRegex(ValueError, 'capabilities'):
            validate_comparison_pair(baseline, dict(candidate, capabilities=['camera', 'simulator_state']))
        request = {'version': 1, 'frame': {'frame_id': 'f', 'sim_time_ns': 12,
                   'encoding': 'rgb8', 'width_px': 2, 'height_px': 2, 'data': bytes(12)}}
        same_request = {'version': 1, 'frame': dict(request['frame'])}
        changed_request = {'version': 1, 'frame': dict(request['frame'], data=bytes([1]) + bytes(11))}
        self.assertEqual(input_lineage_sha256(request), input_lineage_sha256(same_request))
        self.assertNotEqual(input_lineage_sha256(request), input_lineage_sha256(changed_request))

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
            self.assertEqual(result['samples'][0]['input_lineage_sha256'],
                             input_lineage_sha256(request))
            adapter.write_text('def predict(model, request):\n while True: pass\n')
            with self.assertRaises(RuntimeError):
                evaluate(adapter, model, [request], timeout_s=0.1)
            adapter.write_text("def predict(model, request):\n return {'version': 1, 'velocity_ned_m_s': {'x': 2, 'y': 0, 'z': 0}, 'diagnostics': {}}\n")
            with self.assertRaises(ValueError):
                evaluate(adapter, model, [request])
