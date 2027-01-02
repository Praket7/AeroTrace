import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.fit_world_registration import fit_document, main
from aerotrace.native_preparation import PreparationError, world_registration


class WorldRegistrationFitTests(unittest.TestCase):
    def document(self):
        return {'axes_aligned': True, 'world_origin_id': 'gazebo-A', 'px4_origin_id': 'ekf-B',
                'acquisition_clock_provenance': 'paired_clock_mapping', 'clock_uncertainty_ms': 2.5,
                'valid_from_utc': '2027-01-02T00:00:00Z', 'pairs': [
                    {'pair_id': 'a', 'split': 'fit', 'world_enu_m': [0, 0, 0], 'px4_local_ned_m': [1, 2, 3]},
                    {'pair_id': 'b', 'split': 'fit', 'world_enu_m': [1, 0, 0], 'px4_local_ned_m': [1, 3, 3]},
                    {'pair_id': 'c', 'split': 'fit', 'world_enu_m': [0, 1, 0], 'px4_local_ned_m': [2, 2, 3]},
                    {'pair_id': 'd', 'split': 'heldout', 'world_enu_m': [1, 1, 1], 'px4_local_ned_m': [2, 3, 2]}]}

    def test_fit_emits_accepted_registration_and_heldout_report(self):
        reg, report = fit_document(self.document(), hashlib.sha256(b'evidence').hexdigest(), max_heldout_m=0.01)
        self.assertEqual(reg['transform']['translation_ned_m'], [1, 2, 3])
        self.assertEqual(reg['transform']['rotation_ned_from_enu'], [[0, 1, 0], [1, 0, 0], [0, 0, -1]])
        self.assertEqual(reg['provenance']['evidence_sha256'], hashlib.sha256(b'evidence').hexdigest())
        self.assertAlmostEqual(report['heldout_max_m'], 0)

    def test_rejects_missing_clock_axes_pairs_and_outlier(self):
        for key, value in [('axes_aligned', False), ('acquisition_clock_provenance', 'arrival'), ('clock_uncertainty_ms', float('nan'))]:
            data = self.document(); data[key] = value
            with self.assertRaises(PreparationError): fit_document(data, 'a'*64, max_heldout_m=1)
        with self.assertRaisesRegex(PreparationError, 'heldout residual'):
            data = self.document(); data['pairs'][-1]['px4_local_ned_m'][0] += 0.2
            fit_document(data, 'a'*64, max_heldout_m=0.1)

    def test_cli_registration_output_roundtrips_through_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'pairs.json'; source.write_text(json.dumps(self.document()))
            output = root / 'registration.json'; report = root / 'report.json'
            self.assertEqual(main([str(source), '--registration', str(output),
                '--report', str(report), '--max-heldout-m', '0.01']), None)
            loaded = world_registration(**json.loads(output.read_text()))
            self.assertEqual(loaded['transform']['translation_ned_m'], [1, 2, 3])


if __name__ == '__main__': unittest.main()
