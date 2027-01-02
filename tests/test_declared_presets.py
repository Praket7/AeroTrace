import json
from pathlib import Path
import tempfile
import unittest

from scripts.build_declared_presets import build_declared, verify_preset_directory
from scripts.build_scene import MANIFEST


class DeclaredPresetBuildTests(unittest.TestCase):
    def test_two_seeds_repeatable_and_indexed(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'scenarios'
            self.assertEqual(build_declared(output), [42, 43])
            first = {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}
            self.assertEqual(build_declared(output), [42, 43])
            second = {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}
            self.assertEqual(first, second)
            self.assertEqual(json.loads((output / 'index.json').read_text())['seeds'], [42, 43])
            self.assertEqual({p.name for p in (output / '42').iterdir()},
                             {'scene.json', 'scene.sdf', 'browser-scene.json', 'preset-report.json'})

    def test_rejects_invalid_duplicate_and_tampered_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            declaration = tmp / 'declared.json'
            output = tmp / 'scenarios'
            for seeds in ([42, 42], [-1], [True], []):
                declaration.write_text(json.dumps({'schema_version': 1,
                    'layout': 'courtyard-props-v1', 'seeds': seeds}))
                with self.assertRaises(ValueError):
                    build_declared(output, declaration)
            build_declared(output)
            artifact = output / '42' / 'browser-scene.json'
            artifact.write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'artifact mismatch'):
                verify_preset_directory(output / '42', 42, MANIFEST.read_bytes())

    def test_missing_source_and_safe_output_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            output = tmp / 'build' / 'scenarios'
            sibling = tmp / 'build' / 'keep.txt'
            sibling.parent.mkdir()
            sibling.write_text('preserve')
            with self.assertRaises(FileNotFoundError):
                build_declared(output, source=tmp / 'missing.json')
            output.mkdir()
            (output / 'stale').write_text('stale')
            build_declared(output)
            self.assertFalse((output / 'stale').exists())
            self.assertEqual(sibling.read_text(), 'preserve')


if __name__ == '__main__':
    unittest.main()
