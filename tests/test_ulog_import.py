import struct
import io
import importlib.util
import math
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from aerotrace.ulog_import import (RESET_COUNTERS, RESET_DELTAS, ULogImportError,
                                   _attitude_values, _dropout_inventory, _reset_values,
                                   _clock_inventory, _clock_stream,
                                   _require_explicit_clock_mapping,
                                   _state_transition_events,
                                   _validate_ulog_packet_stream, import_ulog,
                                   privacy_safe_export, public_safe_bundle)


class PrivacyExportTests(unittest.TestCase):
    def test_recursively_removes_coordinate_and_identity_fields(self):
        source = {
            'samples': [{'timestamp_us': 12, 'position_ned_m': [1, 2, 3],
                         'latitude_deg': 47.1, 'longitude': -122.2,
                         'gps_fix': {'lat': 47.1, 'lon': -122.2},
                         'vehicle': {'serial_number': 'S-123', 'sys_uuid': 'abc'},
                         'metadata': {'pilot_name': 'Ada', 'site': 'yard'}}],
            'source_path': '/private/flight.ulg', 'vehicle_name': 'test-drone',
        }
        exported = privacy_safe_export(source)
        serialized = __import__('json').dumps(exported).lower()
        for marker in ('47.1', '-122.2', 's-123', 'abc', 'ada', 'yard',
                       '/private/flight.ulg', 'test-drone', 'latitude', 'longitude',
                       'gps_fix', 'serial_number', 'metadata'):
            self.assertNotIn(marker, serialized)
        self.assertEqual(exported['samples'][0]['position_ned_m'], [1, 2, 3])
        self.assertEqual(exported['samples'][0]['timestamp_us'], 12)

    def test_nested_aliases_credentials_and_private_paths_are_redacted(self):
        source = {'nested': {'operator': 'Ada', 'uid': 'abc', 'name': 'airframe',
                             'api_key': 'secret-key', 'auth_token': 'bearer-value',
                             'private_path': '/private/flight.ulg',
                             'home_latitude': 47.1, 'longitude_deg': -122.2},
                  'safe': {'timestamp_us': 12, 'position_ned_m': [1, 2, 3]}}
        exported = privacy_safe_export(source)
        serialized = __import__('json').dumps(exported).lower()
        for marker in ('ada', 'abc', 'airframe', 'secret-key', 'bearer-value',
                       '/private/flight.ulg', '47.1', '-122.2', 'operator', 'uid',
                       'name', 'api_key', 'auth_token', 'private_path', 'latitude'):
            self.assertNotIn(marker, serialized)
        self.assertEqual(exported['safe']['position_ned_m'], [1, 2, 3])

    def test_public_bundle_states_policy_and_attribution_limits(self):
        bundle = public_safe_bundle({'operator': 'Ada', 'timestamp_us': 12})
        self.assertEqual(bundle['recording'], {'timestamp_us': 12})
        self.assertTrue(bundle['redaction_policy']['recursive_key_filter'])
        self.assertIn('not an anonymity guarantee', bundle['redaction_policy']['limitations'])
        self.assertIn('Not supplied', bundle['attribution']['recording_source'])
        self.assertIn('https://docs.px4.io/', bundle['attribution']['format_reference'])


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


class AttitudeMappingTests(unittest.TestCase):
    def test_normalizes_hamilton_wxyz_and_preserves_sample_clock_and_reset(self):
        data = {'q[0]': [2.0], 'q[1]': [0.0], 'q[2]': [0.0], 'q[3]': [2.0],
                'timestamp_sample': [123], 'delta_q_reset[0]': [1.0],
                'delta_q_reset[1]': [0.0], 'delta_q_reset[2]': [0.0],
                'delta_q_reset[3]': [0.0], 'quat_reset_counter': [3]}
        value = _attitude_values(data, 0)
        for actual, expected in zip(value['quaternion_ned_from_frd_wxyz'], [math.sqrt(.5), 0, 0, math.sqrt(.5)]):
            self.assertAlmostEqual(actual, expected, places=15)
        self.assertTrue(value['valid'])
        self.assertEqual(value['timestamp_sample_us'], 123)
        self.assertEqual(value['reset']['quat_reset_counter'], 3)
        self.assertEqual(value['reset']['delta_q_reset_wxyz'], [1, 0, 0, 0])

    def test_missing_nonfinite_and_zero_quaternions_are_invalid(self):
        missing = _attitude_values({'q[0]': [1], 'q[1]': [0]}, 0)
        self.assertIsNone(missing['quaternion_ned_from_frd_wxyz'])
        self.assertFalse(missing['valid'])
        for raw, reason in (([0, 0, 0, 0], 'zero_or_invalid_quaternion_norm'),
                            ([1, 0, math.nan, 0], 'missing_or_nonfinite_quaternion')):
            data = {'q[%d]' % i: [v] for i, v in enumerate(raw)}
            value = _attitude_values(data, 0)
            self.assertIsNone(value['quaternion_ned_from_frd_wxyz'])
            self.assertEqual(value['unavailable'], reason)

    def test_attitude_import_reports_missing_topic_fields_and_resets(self):
        data = {'timestamp': [10, 20], 'q[0]': [1, 1], 'q[1]': [0, 0],
                'q[2]': [0, 0], 'quat_reset_counter': [0, 1]}
        fake_log = SimpleNamespace(file_corruption=False,
            data_list=[SimpleNamespace(name='vehicle_attitude', multi_id=0, data=data)],
            dropouts=[])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'valid-header.ulg'
            path.write_bytes(b'ULog\x01\x12\x35\x01' + bytes(8))
            with patch.dict('sys.modules', {'pyulog': SimpleNamespace(ULog=lambda *a, **k: fake_log)}):
                result = import_ulog(path)
        instance = result['attitude_instances'][0]
        self.assertIn('q[3]', instance['missing_fields'])
        self.assertEqual(instance['reset_fields'], ['quat_reset_counter'])
        self.assertEqual(instance['samples'][1]['reset']['quat_reset_counter'], 1)
        self.assertIsNone(instance['samples'][0]['quaternion_ned_from_frd_wxyz'])


class DropoutInventoryTests(unittest.TestCase):
    def test_preserves_parser_anchor_and_duration_without_expanding_samples(self):
        dropouts = [SimpleNamespace(timestamp=1234567, duration=12),
                    SimpleNamespace(timestamp=9876543, duration=0)]
        self.assertEqual(_dropout_inventory(dropouts), [
            {'timestamp_us': 1234567, 'duration_ms': 12},
            {'timestamp_us': 9876543, 'duration_ms': 0},
        ])

    def test_rejects_negative_dropout_values(self):
        for dropout in (SimpleNamespace(timestamp=-1, duration=2),
                        SimpleNamespace(timestamp=1, duration=-2)):
            with self.subTest(dropout=dropout), self.assertRaises(ULogImportError):
                _dropout_inventory([dropout])

    def test_import_reports_recorded_dropouts_and_missing_components(self):
        data = {
            'timestamp': [10, 20], 'x': [1.0, 2.0], 'y': [3.0, 4.0], 'z': [5.0, 6.0],
            'vx': [7.0, 8.0], 'vy': [9.0, 10.0], 'vz': [11.0, 12.0],
            'xy_valid': [1, 0], 'z_valid': [1, 1],
            'v_xy_valid': [1, 1], 'v_z_valid': [1, 1],
        }
        fake_log = SimpleNamespace(
            file_corruption=False,
            data_list=[SimpleNamespace(name='vehicle_local_position', multi_id=0, data=data)],
            dropouts=[SimpleNamespace(timestamp=10, duration=3)],
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'valid-header.ulg'
            path.write_bytes(b'ULog\x01\x12\x35\x01' + bytes(8))
            with patch.dict('sys.modules', {'pyulog': SimpleNamespace(ULog=lambda *a, **k: fake_log)}):
                result = import_ulog(path)
        self.assertEqual(result['dropouts'], [{'timestamp_us': 10, 'duration_ms': 3}])
        self.assertEqual(result['missing_data']['recorded_dropout_count'], 1)
        self.assertEqual(result['missing_data']['recorded_dropout_duration_ms'], 3)
        self.assertEqual(result['missing_data']['unavailable_component_counts'], {'0': {'x': 1, 'y': 1}})
        self.assertEqual(result['clock_inventory']['domains'][0]['clock'], 'px4_boot_us_unaligned')
        stream = result['clock_inventory']['domains'][0]['streams'][0]
        self.assertEqual(stream['range'], {'min': 10, 'max': 20})
        self.assertEqual(stream['monotonicity'], 'strictly_increasing')
        self.assertEqual(len(result['instances'][0]['samples']), 2)
        self.assertEqual(result['instances'][0]['samples'][1]['position_ned_m'], [None, None, 6.0])


class ClockInventoryTests(unittest.TestCase):
    def test_reports_range_and_monotonicity_without_reordering(self):
        stream = _clock_stream('position', 'px4_boot_us_unaligned', 'us', [100, 100, 90])
        self.assertEqual(stream['range'], {'min': 90, 'max': 100})
        self.assertEqual(stream['monotonicity'], 'non_monotonic')
        self.assertEqual(stream['duplicate_indices'], [1])
        self.assertEqual(stream['decrease_indices'], [2])
        self.assertEqual(stream['count'], 3)

    def test_mixed_domains_remain_separate_and_conversion_requires_mapping(self):
        inventory = _clock_inventory([
            _clock_stream('ulog', 'px4_boot_us_unaligned', 'us', [100, 200]),
            _clock_stream('sim', 'simulation_time_unaligned', 'us', [0, 100]),
        ])
        self.assertEqual([domain['clock'] for domain in inventory['domains']],
                         ['px4_boot_us_unaligned', 'simulation_time_unaligned'])
        with self.assertRaisesRegex(ULogImportError, 'explicit mapping'):
            _require_explicit_clock_mapping('px4_boot_us_unaligned', 'simulation_time_unaligned')
        _require_explicit_clock_mapping('px4_boot_us_unaligned', 'simulation_time_unaligned',
                                        {'offset_us': -100})


class VehicleStatusTransitionTests(unittest.TestCase):
    def test_maps_arming_and_navigation_changes_with_both_source_times(self):
        data = {
            'timestamp': [100, 200, 300, 400],
            'arming_state': [1, 2, 2, 1],
            'nav_state': [0, 0, 14, 14],
            'nav_state_timestamp': [90, 90, 275, 275],
        }
        events = _state_transition_events(data, 3)
        self.assertEqual([event['kind'] for event in events], [
            'arming_state_changed', 'nav_state_changed', 'arming_state_changed',
        ])
        self.assertEqual(events[0], {
            'topic': 'vehicle_status', 'instance': 3, 'kind': 'arming_state_changed',
            'timestamp_us': 200, 'from_code': 1, 'from_name': 'STANDBY',
            'to_code': 2, 'to_name': 'ARMED',
        })
        self.assertEqual(events[1]['timestamp_us'], 300)
        self.assertEqual(events[1]['state_entered_timestamp_us'], 275)
        self.assertEqual((events[1]['from_code'], events[1]['from_name']), (0, 'MANUAL'))
        self.assertEqual((events[1]['to_code'], events[1]['to_name']), (14, 'OFFBOARD'))
        self.assertEqual(events[2]['timestamp_us'], 400)

    def test_unknown_codes_are_preserved_and_repeated_states_are_not_events(self):
        data = {'timestamp': [10, 20, 30, 40],
                'arming_state': [0, 0, 250, 250],
                'nav_state': [0, 240, 240, 0]}
        events = _state_transition_events(data, 0)
        self.assertEqual([event['timestamp_us'] for event in events], [20, 30, 40])
        self.assertEqual(events[0]['to_code'], 240)
        self.assertIsNone(events[0]['to_name'])
        self.assertEqual(events[1]['from_code'], 0)
        self.assertEqual(events[1]['to_code'], 250)
        self.assertIsNone(events[1]['to_name'])
        self.assertEqual((events[2]['from_code'], events[2]['to_code']), (240, 0))
        self.assertIsNone(events[2]['from_name'])

    def test_import_includes_status_transitions_and_missing_topic_warning(self):
        status = {'timestamp': [10, 20], 'arming_state': [1, 2], 'nav_state': [0, 0]}
        fake_log = SimpleNamespace(file_corruption=False,
            data_list=[SimpleNamespace(name='vehicle_status', multi_id=2, data=status)],
            dropouts=[])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'valid-header.ulg'
            path.write_bytes(b'ULog\x01\x12\x35\x01' + bytes(8))
            with patch.dict('sys.modules', {'pyulog': SimpleNamespace(ULog=lambda *a, **k: fake_log)}):
                result = import_ulog(path)
        self.assertEqual(len(result['flight_events']), 1)
        self.assertEqual(result['event_enum_definition'], 'PX4-Autopilot v1.14.0 VehicleStatus.msg')
        self.assertEqual(result['flight_events'][0]['instance'], 2)
        self.assertEqual(result['flight_events'][0]['to_name'], 'ARMED')
        self.assertIn('vehicle_local_position topic missing or empty', result['warnings'])
        self.assertIn('vehicle_attitude topic missing or empty', result['warnings'])


class CommandChannelTests(unittest.TestCase):
    def test_imports_commands_separately_with_instances_times_and_unknown_fields(self):
        attitude = {'timestamp': [100, 200], 'timestamp_sample': [90, 190],
                    'roll_body': [0.1, 0.2], 'mystery': [7.0, 8.0]}
        actuator = {'timestamp': [110], 'noutputs': [2],
                    'output[0]': [1000.0], 'output[1]': [1500.0]}
        fake_log = SimpleNamespace(file_corruption=False, dropouts=[], data_list=[
            SimpleNamespace(name='vehicle_attitude_setpoint', multi_id=2, data=attitude),
            SimpleNamespace(name='actuator_outputs', multi_id=1, data=actuator),
        ])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'valid-header.ulg'
            path.write_bytes(b'ULog\x01\x12\x35\x01' + bytes(8))
            with patch.dict('sys.modules', {'pyulog': SimpleNamespace(ULog=lambda *a, **k: fake_log)}):
                result = import_ulog(path)
        channels = result['command_channels']
        self.assertEqual([(c['topic'], c['instance']) for c in channels], [
            ('vehicle_attitude_setpoint', 2), ('actuator_outputs', 1)])
        self.assertEqual(channels[0]['samples'][0], {
            'timestamp_us': 100, 'timestamp_sample_us': 90,
            'fields': {'roll_body': 0.1, 'mystery': 7.0}})
        self.assertEqual(channels[0]['unsupported_fields'], ['mystery'])
        self.assertEqual(channels[1]['field_units']['output[0]'],
                         'vehicle_configured_natural_output_units')
        self.assertEqual(result['instances'], [])

    def test_rejects_inconsistent_command_field_lengths(self):
        dataset = SimpleNamespace(name='vehicle_rates_setpoint', multi_id=0,
                                  data={'timestamp': [1, 2], 'roll': [0.1]})
        from aerotrace.ulog_import import _command_inventory
        with self.assertRaises(ULogImportError):
            _command_inventory([dataset])

    def test_rates_setpoint_thrust_metadata_matches_pinned_px4_definition(self):
        from aerotrace.ulog_import import _command_field_unit
        unit = 'normalized_-1_to_1_body_ned_frd_axes_negative_z_up'
        self.assertEqual(_command_field_unit('vehicle_rates_setpoint', 'thrust_body[0]'), unit)
        self.assertEqual(_command_field_unit('vehicle_rates_setpoint', 'thrust_body[2]'), unit)
        self.assertEqual(_command_field_unit('vehicle_rates_setpoint', 'roll'), 'rad/s_body_frd')
        self.assertIsNone(_command_field_unit('vehicle_rates_setpoint', 'thrust'))


class ULogPacketValidationTests(unittest.TestCase):
    def test_rejects_bad_header_and_truncated_packets_without_pyulog(self):
        good_header = b'ULog\x01\x12\x35\x01' + bytes(8)
        for data in (b'', b'bad header', good_header[:-1],
                     good_header + b'\x01',
                     good_header + struct.pack('<HB', 2, ord('O')) + b'\x01',
                     good_header[:7] + b'\x02' + good_header[8:]):
            with self.subTest(data=data[-8:]), self.assertRaises(ULogImportError):
                _validate_ulog_packet_stream(io.BytesIO(data))

    def test_accepts_complete_zero_length_packet(self):
        header = b'ULog\x01\x12\x35\x01' + bytes(8)
        _validate_ulog_packet_stream(io.BytesIO(header + struct.pack('<HB', 0, ord('O'))))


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
