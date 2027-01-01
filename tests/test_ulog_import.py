import struct
import importlib.util
import math
import tempfile
import unittest
from pathlib import Path

from aerotrace.ulog_import import (RESET_COUNTERS, RESET_DELTAS, ULogImportError,
                                   _reset_values, import_ulog)


class ResetMappingTests(unittest.TestCase):
    def test_preserves_deltas_counters_and_counter_change_boundary(self):
        data = {
            'delta_xy': [0.0, 2.5], 'delta_z': [0.0, -1.0],
            'delta_vxy': [0.0, 0.25], 'delta_vz': [0.0, -0.5],
            'delta_heading': [0.0, 0.75],
            'xy_reset_counter': [7, 8], 'z_reset_counter': [2, 2],
            'vxy_reset_counter': [1, 2], 'vz_reset_counter': [3, 3],
            'heading_reset_counter': [0, 1],
        }
        first = _reset_values(data, 0)
        second = _reset_values(data, 1)
        self.assertEqual(first[0]['delta_xy'], 0.0)
        self.assertEqual(second[0]['delta_xy'], 2.5)
        self.assertEqual(second[1]['xy_reset_counter'], 8)
        self.assertEqual(second[1]['heading_reset_counter'], 1)
        # Preserve raw observations; consumers can identify boundaries from
        # counter changes without importer-side interpolation or correction.
        self.assertNotEqual(first[1]['xy_reset_counter'], second[1]['xy_reset_counter'])

    def test_missing_reset_fields_stay_missing(self):
        deltas, counters = _reset_values({'timestamp': [10], 'xy_reset_counter': [4]}, 0)
        self.assertEqual(deltas, {})
        self.assertEqual(counters, {'xy_reset_counter': 4})
        self.assertEqual([key for key in RESET_DELTAS if key in {'timestamp': [10]}], [])
        self.assertEqual([key for key in RESET_COUNTERS if key in {'xy_reset_counter': [4]}], ['xy_reset_counter'])

    def test_nonfinite_delta_is_json_null(self):
        deltas, _ = _reset_values({'delta_xy': [math.nan]}, 0)
        self.assertIsNone(deltas['delta_xy'])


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
