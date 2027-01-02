import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.build_scene import MANIFEST
from scripts.scenario_preset import LAYOUT, build, create


class ScenarioPresetTests(unittest.TestCase):
    def test_repeatable_outputs_and_report_hashes(self):
        source = MANIFEST.read_bytes()
        files, report = build(source, LAYOUT, 42)
        self.assertEqual((files, report), build(source, LAYOUT, 42))
        self.assertEqual(report['source_manifest_sha256'], hashlib.sha256(source).hexdigest())
        for name, content in files.items():
            self.assertEqual(report['scene_sha256'][name], hashlib.sha256(content).hexdigest())
        identity = {key: report[key] for key in ('schema_version', 'generator_version', 'layout',
                                                  'seed', 'source_manifest_sha256', 'variation', 'scene_sha256')}
        canonical = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(report['identity_sha256'], hashlib.sha256(canonical).hexdigest())
        self.assertEqual(report['scene_sha256']['scene.sdf'],
                         'dc4554397a07b08f70db442e82cc8ca5cb3857c66511934e4e239e2facbc7c40')
        self.assertGreater(len({build(source, LAYOUT, seed)[1]['scene_sha256']['scene.sdf']
                                for seed in range(20)}), 1)
        same_geometry = next(seed for seed in range(43, 100)
                             if build(source, LAYOUT, seed)[1]['scene_sha256']['scene.sdf'] == report['scene_sha256']['scene.sdf'])
        self.assertNotEqual(build(source, LAYOUT, same_geometry)[1]['identity_sha256'], report['identity_sha256'])

    def test_rejects_unsupported_layout_and_seed(self):
        base = json.loads(MANIFEST.read_bytes())
        for layout, seed in [('unknown', 1), (LAYOUT, -1), (LAYOUT, 2**32), (LAYOUT, True)]:
            with self.subTest(layout=layout, seed=seed), self.assertRaises(ValueError):
                create(base, layout, seed)
        next(o for o in base['objects'] if o['id'] == 'cabinet_3')['center_m'][0] = 12
        with self.assertRaises(ValueError):
            create(base, LAYOUT, 1)

    def test_cli_writes_matching_files_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, '-m', 'scripts.scenario_preset', '--layout', LAYOUT,
                   '--seed', '42', '--output-dir', tmp]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            report = json.loads(result.stdout)
            self.assertEqual(report, json.loads((Path(tmp) / 'preset-report.json').read_text()))
            for name, digest in report['scene_sha256'].items():
                self.assertEqual(hashlib.sha256((Path(tmp) / name).read_bytes()).hexdigest(), digest)
            cmd[4] = 'unsupported'
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
