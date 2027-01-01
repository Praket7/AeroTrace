import json
import math
from pathlib import Path
import unittest

from aerotrace.telemetry import map_local_position


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.message = json.loads(Path('fixtures/telemetry-synthetic.json').read_text())
        self.metadata = dict(source_system=1, source_component=1,
                             arrival_utc='2027-01-01T00:00:00Z', provenance='synthetic_fixture')

    def test_mapping_preserves_axes_units_and_clock(self):
        result = map_local_position(self.message, **self.metadata)
        self.assertEqual(result.status, 'available')
        self.assertEqual(result.sample.position_m, (3.0, -2.0, -4.0))
        self.assertEqual(result.sample.velocity_m_s, (0.5, 0.0, -0.25))
        self.assertEqual(result.sample.frame, 'px4_local_ned')
        self.assertEqual(result.sample.source_time_ms, 1200)
        self.assertEqual(result.sample.source_clock, 'mavlink_time_boot_ms_unaligned')
        self.assertEqual(result.sample.arrival_utc, self.metadata['arrival_utc'])

    def test_missing_and_malformed_messages(self):
        messages = [None, {}, {'mavpackettype': 'ATTITUDE'}]
        for key, value in [('x', None), ('vy', True), ('z', math.nan), ('vx', math.inf),
                           ('time_boot_ms', -1), ('time_boot_ms', 2**32), ('time_boot_ms', 1.5)]:
            messages.append({**self.message, key: value})
        for message in messages:
            with self.subTest(message=message):
                result = map_local_position(message, **self.metadata)
                self.assertEqual(result.status, 'unavailable')
                self.assertIsNone(result.sample)
                self.assertTrue(result.reason)

    def test_invalid_metadata(self):
        for changes in ({'source_system': 0}, {'source_component': True},
                        {'arrival_utc': 'invalid'}, {'arrival_utc': '2027-01-01Z'}, {'provenance': 'live'}):
            with self.subTest(changes=changes):
                self.assertEqual(map_local_position(self.message, **{**self.metadata, **changes}).status,
                                 'unavailable')


if __name__ == '__main__':
    unittest.main()
