import copy
import unittest

from aerotrace.observer_protocol import ProtocolError, decode, encode, negotiate, validate


class ObserverProtocolTests(unittest.TestCase):
    def setUp(self):
        self.message = {
            'version': 1, 'type': 'local_position',
            'source': {'kind': 'fixture', 'id': 'synthetic-vehicle', 'mode': 'synthetic'},
            'timestamp': {'clock': 'fixture_boot', 'value': 1234, 'unit': 'ms',
                          'arrival_utc': '2027-01-01T00:00:01Z'},
            'payload': {'reference_frame': 'px4_local_ned', 'position_m': [1, 2, -3],
                        'velocity_m_s': [0.1, 0, -0.2]},
        }

    def test_round_trip_preserves_labels_and_units(self):
        self.assertEqual(decode(encode(self.message, [1]), [1]), self.message)
        self.assertEqual(negotiate([2, 1]), 1)

    def test_incompatible_clients_and_messages_are_rejected(self):
        for versions in ([], [2], [True], [1, 1], '1'):
            with self.subTest(versions=versions), self.assertRaises(ProtocolError):
                validate(self.message, versions)
        for version in (2, True, '1'):
            message = copy.deepcopy(self.message)
            message['version'] = version
            with self.subTest(version=version), self.assertRaises(ProtocolError):
                validate(message, [1])

    def test_missing_unknown_and_invalid_fields_rejected(self):
        cases = [('source', 'mode', 'live'), ('source', 'id', ''),
                 ('timestamp', 'unit', 'ticks'), ('timestamp', 'clock', ''),
                 ('timestamp', 'value', 2**53), ('timestamp', 'arrival_utc', 'bad'),
                 ('payload', 'reference_frame', ''), ('payload', 'position_m', [1, float('nan'), 3])]
        for section, key, value in cases:
            message = copy.deepcopy(self.message)
            message[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(ProtocolError):
                validate(message, [1])
        for mutation in ('missing', 'extra'):
            message = copy.deepcopy(self.message)
            if mutation == 'missing':
                del message['timestamp']['unit']
            else:
                message['payload']['orientation'] = [0, 0, 0, 1]
            with self.subTest(mutation=mutation), self.assertRaises(ProtocolError):
                validate(message, [1])

    def test_rejects_bad_json_and_duplicate_keys(self):
        for data in ('{', '{"version":1,"version":1}', 'NaN'):
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                decode(data, [1])


if __name__ == '__main__':
    unittest.main()
