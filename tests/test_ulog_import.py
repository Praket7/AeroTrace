import struct
import importlib.util
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.ulog_import import ULogImportError, import_ulog


def packet(kind, payload):
    return struct.pack('<HB', len(payload), ord(kind)) + payload


def fixture(include_z=True, version=1):
    # Invented ULog bytes; no flight or simulator recording.
    fmt = b'vehicle_local_position:uint64_t timestamp;float x;float y;'
    if include_z:
        fmt += b'float z;'
    fmt += b'float vx;float vy;float vz;bool xy_valid;bool z_valid;bool v_xy_valid;bool v_z_valid;'
    values = struct.pack('<Q', 1234567) + struct.pack('<ff', 1, -2)
    if include_z:
        values += struct.pack('<f', 3)
    values += struct.pack('<fffBBBB', 4, 5, 6, 1, 1, 0, 1)
    return (b'ULog\x01\x12\x35' + bytes([version]) + struct.pack('<Q', 1000000)
            + packet('F', fmt) + packet('A', struct.pack('<BH', 0, 1) + b'vehicle_local_position')
            + packet('D', struct.pack('<H', 1) + values))


@unittest.skipUnless(importlib.util.find_spec('pyulog'), 'optional pyulog dependency not installed')
class ImportTests(unittest.TestCase):
    def load(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'synthetic.ulg'
            path.write_bytes(data)
            return import_ulog(path)

    def test_synthetic_binary_and_validity(self):
        result = self.load(fixture())
        sample = result['instances'][0]['samples'][0]
        self.assertEqual(sample['timestamp_us'], 1234567)
        self.assertEqual(sample['position_ned_m'], [1, -2, 3])
        self.assertEqual(sample['velocity_ned_m_s'], [None, None, 6])
        self.assertEqual(sample['unavailable'], ['vx', 'vy'])
        self.assertEqual(result['clock'], 'px4_boot_us_unaligned')

    def test_version_zero_header_is_supported(self):
        result = self.load(fixture(version=0))
        self.assertEqual(len(result['instances'][0]['samples']), 1)
        self.assertEqual(result['instances'][0]['samples'][0]['position_ned_m'], [1, -2, 3])

    def test_upstream_pyulog_sample(self):
        # This reference is kept in the operations reference-data directory,
        # outside Git until its data-specific redistribution rights are clear.
        reference_dir = Path(__file__).resolve().parents[3] / 'reference-data'
        manifest_path = Path(__file__).resolve().parents[1] / 'reference-data' / 'manifest.json'
        sample_path = reference_dir / 'px4-pyulog-sample.ulg'
        if not manifest_path.exists() or not sample_path.exists():
            self.skipTest('external upstream reference sample is unavailable')
        manifest = json.loads(manifest_path.read_text())
        manifest = manifest['assets'][0]
        self.assertEqual(manifest['url'], 'https://raw.githubusercontent.com/PX4/pyulog/07efc5ba91eea280fa48b6f8a061c9512c7b5c2b/test/sample.ulg')
        self.assertEqual(manifest['sha256'], '81952e6059bc095717e7911c010e07f85749d6b04d332a5ffc51575a3fd0a558')
        sample = sample_path.read_bytes()
        self.assertEqual(hashlib.sha256(sample).hexdigest(), manifest['sha256'])
        self.assertEqual(len(sample), manifest['bytes'])
        self.assertEqual(sample[7], 0)
        result = import_ulog(sample_path)
        self.assertEqual(len(result['instances']), 1)
        self.assertEqual(len(result['instances'][0]['samples']), 678)

    def test_missing_field_and_topic(self):
        result = self.load(fixture(False))
        self.assertIn('z', result['instances'][0]['missing_fields'])
        self.assertEqual(result['instances'][0]['samples'][0]['position_ned_m'], [1, -2, None])
        self.assertTrue(self.load(b'ULog\x01\x12\x35\x01' + bytes(8))['warnings'])

    def test_malformed(self):
        for data in (b'', b'bad header', fixture()[:-1], fixture() + b'\x01', fixture(version=2)):
            with self.subTest(data=data[-8:]), self.assertRaises(ULogImportError):
                self.load(data)


if __name__ == '__main__':
    unittest.main()
