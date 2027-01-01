import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.validate_assets import validate


class PublicAssetProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'web').mkdir()
        self.asset = self.root / 'web/app.js'
        self.asset.write_bytes(b'public app')
        self.record = {'path': 'web/app.js', 'origin': 'repository-authored',
                       'source': 'AeroTrace repository; project LICENSE',
                       'license': 'MIT', 'redistribution': 'permitted',
                       'sha256': hashlib.sha256(b'public app').hexdigest()}
        self.manifest = {'recursive': ['web'], 'files': [self.record]}

    def test_valid_inventory_and_tampering(self):
        self.assertEqual([], validate(self.root, self.manifest))
        self.asset.write_bytes(b'tampered')
        self.assertTrue(any('SHA-256 mismatch' in i for i in validate(self.root, self.manifest)))

    def test_unknown_license_fails_closed(self):
        self.record['license'] = 'unknown'
        self.assertTrue(any('unknown license' in i for i in validate(self.root, self.manifest)))

    def test_accidentally_packaged_unrecorded_restricted_file_fails(self):
        (self.root / 'web/restricted-reference.png').write_bytes(b'private reference')
        issues = validate(self.root, self.manifest)
        self.assertTrue(any('restricted-reference.png: shipped file missing provenance record' in i
                            for i in issues))

    def test_missing_and_duplicate_records(self):
        missing = dict(self.record, path='web/missing.js')
        self.assertTrue(any('build input missing' in i for i in validate(
            self.root, {'recursive': ['web'], 'files': [missing]})))
        self.assertTrue(any('duplicate record' in i for i in validate(
            self.root, {'recursive': ['web'], 'files': [self.record, self.record]})))

    def test_shipped_manifest_passes_and_unknown_repository_inventory_is_not_public(self):
        manifest = json.loads((Path(__file__).resolve().parents[1] /
                               'scene/manifests/public-assets.json').read_text())
        root = Path(__file__).resolve().parents[1]
        self.assertEqual([], validate(root, manifest))
        self.assertFalse(any(record['path'].startswith('docs/visual-references/')
                             for record in manifest['files']))

    def test_public_build_gate_passes(self):
        result = subprocess.run([sys.executable, 'scripts/validate_assets.py'],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
