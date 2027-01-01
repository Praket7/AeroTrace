import json
import math
import unittest
from pathlib import Path

from aerotrace.physical_reference import summarize


class PhysicalReferenceTest(unittest.TestCase):
    def test_synthetic_residuals_and_envelope(self):
        fixture = json.loads(Path('fixtures/physical-reference-synthetic.json').read_text())
        result = summarize(fixture['samples'], fixture['envelope'])
        self.assertAlmostEqual(result['mean_residual'], -0.05)
        self.assertAlmostEqual(result['rmse'], math.sqrt(0.025))
        self.assertEqual(result['outside_envelope'], [False, True])
        for uncertainty in result['sample_standard_uncertainties']:
            self.assertAlmostEqual(uncertainty, 0.05)

    def test_invalid_inputs_are_rejected(self):
        sample = {'value': 1, 'reference': 0, 'u_value': 0.1,
                  'u_reference': 0.2, 'conditions': {'speed': 1}}
        for samples, envelope in [([], {'speed': [0, 2]}),
                                  ([dict(sample, u_value=-1)], {'speed': [0, 2]}),
                                  ([dict(sample, value=float('nan'))], {'speed': [0, 2]}),
                                  ([sample], {'speed': [2, 0]}),
                                  ([sample], {'altitude': [0, 2]})]:
            with self.subTest(samples=samples, envelope=envelope):
                with self.assertRaises(ValueError):
                    summarize(samples, envelope)


if __name__ == '__main__':
    unittest.main()
