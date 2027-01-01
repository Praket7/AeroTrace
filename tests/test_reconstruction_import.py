import copy
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.reconstruction_import import ReconstructionError, load_reconstruction, validate_reconstruction

ROOT = Path(__file__).resolve().parents[1] / 'fixtures' / 'reconstruction'


class ReconstructionImportTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / 'manifest.json').read_text())

    def test_fixture(self):
        self.assertEqual(load_reconstruction(ROOT / 'manifest.json'), {'scale_relative_error': 0.0, 'coverage_cells': 1, 'minimum_views_per_cell': 2})

    def test_invalid_evidence(self):
        cases = [
            ('permission', lambda m: m.update(permitted=False)),
            ('redistribution', lambda m: m.update(redistributable=False)),
            ('privacy', lambda m: m.update(privacy_review=' ')),
            ('independence', lambda m: m['scale'].update(independent_of_reconstruction=False)),
            ('scale', lambda m: m['scale'].update(reconstructed_distance_m=1.1)),
            ('nan', lambda m: m['scale'].update(reference_distance_m=float('nan'))),
            ('coverage', lambda m: m['coverage']['cells'][0].update(views=1)),
            ('duplicate', lambda m: m['coverage']['cells'].append(dict(m['coverage']['cells'][0]))),
            ('traversal', lambda m: m['asset'].update(path='../geometry.json')),
            ('hash', lambda m: m['asset'].update(sha256='0' * 64)),
            ('units', lambda m: m['frame'].update(units='ft')),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                candidate = copy.deepcopy(self.manifest)
                mutate(candidate)
                with self.assertRaises(ReconstructionError):
                    validate_reconstruction(candidate, ROOT)

    def test_symlink_escape_and_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'escape').symlink_to(ROOT / 'geometry.json')
            self.manifest['asset']['path'] = 'escape'
            with self.assertRaises(ReconstructionError):
                validate_reconstruction(self.manifest, root)
            self.manifest['asset']['path'] = 'missing'
            with self.assertRaises(ReconstructionError):
                validate_reconstruction(self.manifest, root)


if __name__ == '__main__':
    unittest.main()
