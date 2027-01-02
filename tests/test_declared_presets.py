import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import scripts.build_declared_presets as builder
from scripts.build_declared_presets import build_declared, verify_preset_directory
from scripts.build_scene import MANIFEST


class DeclaredPresetBuildTests(unittest.TestCase):
    def test_cli_runs_from_external_directory_without_pythonpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / 'generated' / 'scenarios'
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            result = subprocess.run(
                [sys.executable, str(Path(builder.__file__).resolve()), '--output', str(output)],
                cwd=root, env=env, capture_output=True, text=True, check=True)
            self.assertIn('42, 43', result.stdout)
            self.assertEqual(json.loads((output / 'index.json').read_text())['seeds'], [42, 43])
            self.assertEqual(len(list(output.rglob('scene.sdf'))), 2)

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
            with self.assertRaisesRegex(ValueError, 'unowned'):
                build_declared(output)
            self.assertEqual((output / 'stale').read_text(), 'stale')
            (output / 'stale').unlink()
            output.rmdir()
            build_declared(output)
            self.assertFalse((output / 'stale').exists())
            self.assertEqual(sibling.read_text(), 'preserve')

    def test_refuses_existing_user_files_symlinks_and_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user_dir = root / 'user-data'
            user_dir.mkdir()
            user_file = user_dir / 'keep.txt'
            user_file.write_text('precious')
            with self.assertRaisesRegex(ValueError, 'unowned'):
                build_declared(user_dir)
            self.assertEqual(user_file.read_text(), 'precious')
            link = root / 'linked-output'
            link.symlink_to(user_dir, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                build_declared(link)
            parent_link = root / 'linked-parent'
            parent_link.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                build_declared(parent_link / 'new-output')
            with self.assertRaisesRegex(ValueError, 'traversal'):
                build_declared(root / 'nested' / '..' / 'escaped')
            self.assertEqual(user_file.read_text(), 'precious')

    def test_generation_failure_preserves_previous_output_and_cleans_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'scenarios'
            build_declared(output)
            before = {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}
            with patch.object(builder, 'build', side_effect=RuntimeError('fixture failure')):
                with self.assertRaisesRegex(RuntimeError, 'fixture failure'):
                    build_declared(output)
            after = {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}
            self.assertEqual(before, after)
            self.assertEqual(list(output.parent.glob('.scenarios.staging-*')), [])
            self.assertEqual(list(output.parent.glob('.scenarios.backup-*')), [])

    def test_concurrent_build_is_rejected_without_sharing_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'scenarios'
            entered, release = threading.Event(), threading.Event()
            original_build = builder.build

            def slow_build(*args):
                entered.set()
                release.wait(timeout=5)
                return original_build(*args)

            with patch.object(builder, 'build', side_effect=slow_build):
                with ThreadPoolExecutor(max_workers=1) as pool:
                    running = pool.submit(build_declared, output)
                    self.assertTrue(entered.wait(timeout=5))
                    self.assertEqual(len(list(output.parent.glob('.scenarios.staging-*'))), 1)
                    with self.assertRaisesRegex(ValueError, 'another preset build'):
                        build_declared(output)
                    release.set()
                    self.assertEqual(running.result(timeout=10), [42, 43])
            self.assertEqual(list(output.parent.glob('.scenarios.staging-*')), [])


if __name__ == '__main__':
    unittest.main()
