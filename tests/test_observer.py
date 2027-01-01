import json
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_observer


class ObserverMeshTest(unittest.TestCase):
    def test_mesh_bounds_pivots_and_attachment(self):
        metadata = json.loads((ROOT / 'scene/observer/x500-observer.json').read_text())
        mesh = (ROOT / 'scene/observer' / metadata['mesh']).read_text()
        self.assertEqual(mesh, build_observer.generate())
        groups = {}
        for line in mesh.splitlines():
            if line.startswith('o '):
                name = line[2:]
                groups[name] = []
            elif line.startswith('v '):
                groups[name].append([float(x) for x in line.split()[1:]])
        vertices = [v for group in groups.values() for v in group]
        for axis in range(3):
            self.assertAlmostEqual(min(v[axis] for v in vertices), metadata['bounds_m']['min'][axis], places=8)
            self.assertAlmostEqual(max(v[axis] for v in vertices), metadata['bounds_m']['max'][axis], places=8)
        self.assertEqual(metadata['pivot_m'], [0, 0, 0])
        for i, pivot in enumerate(metadata['rotor_pivots_m']):
            self.assertEqual(tuple(pivot), build_observer.ROTOR_CENTERS[i])
            for axis in range(3):
                self.assertAlmostEqual(sum(v[axis] for v in groups[f'rotor_{i}']) / 8, pivot[axis])
            self.assertAlmostEqual(max(v[0] for v in groups[f'rotor_{i}']) - min(v[0] for v in groups[f'rotor_{i}']), build_observer.ROTOR_DIAMETER)
        self.assertAlmostEqual(max(v[2] for v in groups['camera_mount']), min(v[2] for v in groups['body']))
        self.assertAlmostEqual(max(v[2] for v in groups['camera_lens']), min(v[2] for v in groups['camera_mount']))
        self.assertTrue(all(math.isfinite(x) for v in vertices for x in v))


if __name__ == '__main__':
    unittest.main()
