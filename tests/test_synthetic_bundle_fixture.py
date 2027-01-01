"""Regression checks for a small, explicitly synthetic evidence bundle."""
import hashlib
import math
import tempfile
import unittest
from pathlib import Path

from aerotrace.bundle import import_bundle
from aerotrace.telemetry_stream import read_records

FIXTURE = Path(__file__).parent / 'fixtures' / 'synthetic_run'


def decode():
    manifest, artifacts = import_bundle(FIXTURE)
    # Consume the verified byte snapshot, rather than reopening the bundle path.
    with tempfile.TemporaryDirectory() as directory:
        stream = Path(directory) / 'telemetry.jsonl'
        stream.write_bytes(artifacts[manifest['artifacts']['telemetry']])
        records = read_records(stream)
    return manifest, artifacts, records


class SyntheticBundleFixtureTests(unittest.TestCase):
    def test_repeatable_decode_and_known_outcomes(self):
        first = decode()
        self.assertEqual(first, decode())
        manifest, artifacts, records = first
        self.assertEqual(manifest['run_id'], 'synthetic-fixture-001')
        self.assertEqual(hashlib.sha256(artifacts[manifest['artifacts']['scene']]).hexdigest(),
                         manifest['scene']['sha256'])
        camera = manifest['camera']
        pixels = artifacts[camera['path']]
        self.assertEqual((camera['encoding'], camera['width_px'], camera['height_px'], camera['step_bytes']),
                         ('mono8', 2, 2, 2))
        self.assertEqual(len(pixels), camera['height_px'] * camera['step_bytes'])
        self.assertEqual(list(pixels), [0, 64, 128, 255])
        poses = [r for r in records if r['kind'] == 'pose']
        events = [r for r in records if r['kind'] == 'event']
        self.assertEqual([r['source_time'] for r in poses], [
            {'value': 0, 'unit': 'ns', 'clock': 'synthetic_sim'},
            {'value': 1000000000, 'unit': 'ns', 'clock': 'synthetic_sim'}])
        self.assertTrue(all(r['frame'] == 'world_ENU' and r['measurements']['position']['unit'] == 'm' for r in poses))
        self.assertEqual([(r['name'], r['source_time']['value']) for r in events], [('touchdown', 1000000000)])
        positions = [r['measurements']['position']['value'] for r in poses]
        horizontal_initial_m = math.hypot(*positions[0][:2])
        horizontal_touchdown_m = math.hypot(*positions[-1][:2])
        duration_s = (events[0]['source_time']['value'] - poses[0]['source_time']['value']) / 1e9
        self.assertEqual((horizontal_initial_m, horizontal_touchdown_m, duration_s), (5.0, 0.0, 1.0))


if __name__ == '__main__':
    unittest.main()
