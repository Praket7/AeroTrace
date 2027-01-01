import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.telemetry_stream import TelemetryStreamError, append_record, read_records


class TelemetryStreamTests(unittest.TestCase):
    def test_round_trip_mixed_records_and_reopen(self):
        stamp = {'value': 4294967295, 'unit': 'ms', 'clock': 'px4_boot_unaligned'}
        records = [
            {'schema_version': 1, 'kind': 'pose', 'source': 'fixture', 'source_time': stamp,
             'arrival_utc': '2027-01-01T01:02:03.123456Z', 'frame': 'px4_local_ned',
             'body_frame': 'frd', 'orientation_convention': 'quaternion wxyz',
             'measurements': {'position': {'value': [1.2, -3, 4], 'unit': 'm'},
                              'orientation': {'value': [1, 0, 0, 0], 'unit': '1'}}},
            {'schema_version': 1, 'kind': 'action', 'source': 'fixture', 'source_time': {'value': 2.5, 'unit': 's', 'clock': 'simulation'},
             'frame': 'body_frd', 'measurements': {'thrust': {'value': 0.4, 'unit': 'normalized'}}},
            {'schema_version': 1, 'kind': 'event', 'source': 'fixture', 'source_time': stamp,
             'name': 'tracking_lost', 'details': {'reason': 'synthetic'}}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'stream.jsonl'
            for record in records:
                append_record(path, record)
            self.assertEqual(read_records(path), records)

    def test_reject_invalid_and_incomplete_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'stream.jsonl'
            base = {'schema_version': 1, 'kind': 'action', 'source': 'fixture',
                    'source_time': {'value': 1, 'unit': 'ms', 'clock': 'boot'},
                    'frame': 'body', 'measurements': {'x': {'value': 1, 'unit': 'm'}}}
            for change in ({'schema_version': 1.0}, {'source_time': {'value': 1, 'unit': 'ms'}},
                           {'measurements': {'x': {'value': float('nan'), 'unit': 'm'}}},
                           {'measurements': {'x': {'value': 1}}}):
                with self.subTest(change=change), self.assertRaises(TelemetryStreamError):
                    append_record(path, dict(base, **change))
            self.assertFalse(path.exists())
            path.write_text(json.dumps(base), encoding='utf-8')
            with self.assertRaisesRegex(TelemetryStreamError, 'line 1'):
                read_records(path)
            with self.assertRaisesRegex(TelemetryStreamError, 'incomplete line'):
                append_record(path, base)
