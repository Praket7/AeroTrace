"""Opt-in independent oracle against the pinned upstream ULog sample.

Set AEROTRACE_ULOG_ORACLE_PATH to a locally permitted copy of the sample.
The log is intentionally not stored in this repository.
"""
import hashlib
import importlib.util
import json
import os
import unittest
from pathlib import Path

from aerotrace.ulog_import import import_ulog


REPO = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((REPO / 'reference-data' / 'manifest.json').read_text())['assets'][0]
LOG_PATH = os.environ.get('AEROTRACE_ULOG_ORACLE_PATH')


@unittest.skipUnless(LOG_PATH, 'set AEROTRACE_ULOG_ORACLE_PATH to opt in to the real-log oracle')
@unittest.skipUnless(importlib.util.find_spec('pyulog'), 'optional pyulog dependency not installed')
class PinnedLogOracleTests(unittest.TestCase):
    def test_import_matches_direct_pyulog_decode(self):
        from pyulog import ULog

        path = Path(LOG_PATH)
        self.assertTrue(path.is_file(), f'AEROTRACE_ULOG_ORACLE_PATH is not a file: {path}')
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(len(raw), MANIFEST['bytes'])
        self.assertEqual(digest, MANIFEST['sha256'])

        direct = ULog(str(path), message_name_filter_list=['vehicle_local_position'])
        self.assertFalse(direct.file_corruption)
        source_sets = [d for d in direct.data_list if d.name == 'vehicle_local_position']
        imported = import_ulog(path)
        expected_dropouts = [
            {'timestamp_us': int(item.timestamp), 'duration_ms': int(item.duration)}
            for item in decoded.dropouts
        ]
        self.assertEqual(imported['dropouts'], expected_dropouts)
        self.assertEqual(imported['missing_data']['recorded_dropout_count'], len(decoded.dropouts))
        self.assertEqual(imported['missing_data']['recorded_dropout_duration_ms'],
                         sum(int(item.duration) for item in decoded.dropouts))
        self.assertEqual(len(imported['instances']), len(source_sets))

        selected = []
        total = 0
        for src, dst in zip(source_sets, imported['instances']):
            self.assertEqual(int(dst['instance']), int(src.multi_id))
            data = src.data
            reset_fields = ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading',
                            'xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                            'vz_reset_counter', 'heading_reset_counter')
            self.assertEqual(dst['reset_delta_fields'], [k for k in reset_fields[:5] if k in data])
            self.assertEqual(dst['reset_counter_fields'], [k for k in reset_fields[5:] if k in data])
            samples = dst['samples']
            count = len(data['timestamp'])
            self.assertEqual(len(samples), count)
            self.assertEqual([s['timestamp_us'] for s in samples], [int(t) for t in data['timestamp']])
            total += count

            # Compare representative positions and velocities directly, while
            # honoring the same validity semantics as the documented importer.
            indices = sorted(set((0, count // 2, count - 1))) if count else []
            for index in indices:
                sample = samples[index]
                for key in reset_fields:
                    if key in data:
                        group = 'reset_deltas' if key.startswith('delta_') else 'reset_counters'
                        expected_reset = float(data[key][index]) if key.startswith('delta_') else int(data[key][index])
                        self.assertEqual(sample[group][key], expected_reset)
                for output, fields, validities in (
                    ('position_ned_m', ('x', 'y', 'z'), ('xy_valid', 'xy_valid', 'z_valid')),
                    ('velocity_ned_m_s', ('vx', 'vy', 'vz'), ('v_xy_valid', 'v_xy_valid', 'v_z_valid')),
                ):
                    expected = []
                    for field, valid in zip(fields, validities):
                        value = float(data[field][index])
                        expected.append(value if bool(data[valid][index]) else None)
                    for actual, expected_value in zip(sample[output], expected):
                        if expected_value is None:
                            self.assertIsNone(actual)
                        else:
                            self.assertAlmostEqual(actual, expected_value, places=6)
                selected.append({
                    'instance': int(src.multi_id),
                    'sample_index': index,
                    'timestamp_us': int(data['timestamp'][index]),
                    'position_ned_m': samples[index]['position_ned_m'],
                    'velocity_ned_m_s': samples[index]['velocity_ned_m_s'],
                })

        self.assertEqual(total, 678)
        report = {
            'asset_id': MANIFEST['id'],
            'source_url': MANIFEST['url'],
            'sha256': digest,
            'bytes': len(raw),
            'decoder': 'pyulog 1.2.3',
            'topic': 'vehicle_local_position',
            'instances': len(source_sets),
            'samples': total,
            'reset_fields_present': sorted({
                key for src in source_sets for key in src.data
                if key in ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading',
                           'xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                           'vz_reset_counter', 'heading_reset_counter')
            }),
            'selected_checks': selected,
            'dropouts': imported['dropouts'],
            'unavailable_component_counts': imported['missing_data']['unavailable_component_counts'],
            'interpretation': 'PX4 estimator outputs; source estimates, not independent ground truth',
        }
        print('ULOG_ORACLE_REPORT=' + json.dumps(report, separators=(',', ':')))


if __name__ == '__main__':
    unittest.main()
