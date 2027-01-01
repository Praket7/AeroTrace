import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.validate_assets import validate


class AssetProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'scene').mkdir()
        self.asset = self.root / 'scene/test.obj'
        self.asset.write_bytes(b'geometry')
        self.record = {'path': 'scene/test.obj', 'origin': 'repository-generated',
                       'source_url': None, 'source_url_reason': 'Original geometry',
                       'license': 'MIT', 'redistribution': 'permitted', 'units': 'm',
                       'sha256': hashlib.sha256(b'geometry').hexdigest()}

    def check(self):
        return validate(self.root, {'assets': [self.record]})

    def test_complete_and_changed_asset(self):
        self.assertEqual([], self.check())
        self.asset.write_bytes(b'changed')
        self.assertTrue(any('SHA-256 mismatch' in issue for issue in self.check()))

    def test_missing_and_duplicate_records(self):
        self.assertTrue(any('missing provenance record' in i for i in validate(self.root, {'assets': []})))
        self.assertTrue(any('duplicate' in i for i in validate(self.root, {'assets': [self.record, self.record]})))

    def test_missing_required_fields_and_external_url(self):
        self.record.update(origin='external', source_url=None, license=None,
                           redistribution='unknown', units='', sha256='bad')
        issues = ' '.join(self.check())
        for text in ('source URL', 'license', 'redistribution', 'units', 'SHA-256', 'author', 'original_file_hash'):
            self.assertIn(text, issues)

    def test_invalid_url_and_missing_asset(self):
        self.record['source_url'] = 'file:///tmp/source'
        self.assertTrue(any('invalid source URL' in i for i in self.check()))
        self.asset.unlink()
        self.assertTrue(any('asset missing' in i for i in self.check()))


if __name__ == '__main__':
    unittest.main()
