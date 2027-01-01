import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('baseline_repeat', ROOT / 'scripts/baseline_repeat.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RepeatTests(unittest.TestCase):
    def test_fixture_repeat_and_variation(self):
        report = module.repeat(3)
        self.assertEqual([t['status'] for t in report['trials']], ['completed'] * 3)
        self.assertEqual(report['summary']['sample_count'], 3)
        self.assertEqual(report['summary']['range'], 0)
        self.assertEqual(report['trials'][0]['result'], report['trials'][1]['result'])

    def test_failure_and_missing_sample_are_retained(self):
        results = iter([RuntimeError('fixture failure'), {'samples': []},
                        {'samples': [{'fixture_offset_ns': 0, 'right_m_s': 0.2}]}])
        def runner():
            result = next(results)
            if isinstance(result, Exception):
                raise result
            return result
        report = module.repeat(3, runner)
        self.assertEqual(report['trials'][0]['error']['message'], 'fixture failure')
        self.assertEqual(report['summary']['missing_completed_trials'], 1)
        self.assertEqual(report['summary']['sample_count'], 1)
        self.assertEqual(report['summary']['mean'], 0.2)
        self.assertEqual(report['summary']['range'], 0)

    def test_no_values_and_minimum_trials(self):
        report = module.repeat(2, lambda: {'samples': []})
        self.assertIsNone(report['summary']['range'])
        with self.assertRaises(ValueError):
            module.repeat(1)


if __name__ == '__main__':
    unittest.main()
