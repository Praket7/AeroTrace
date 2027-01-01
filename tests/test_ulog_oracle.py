"""Opt-in independent oracle against the pinned upstream ULog sample.

Set AEROTRACE_ULOG_ORACLE_PATH to a locally permitted copy of the sample.
The log is intentionally not stored in this repository.
"""
import hashlib
import importlib.util
import json
import math
import os
import unittest
from pathlib import Path

from aerotrace.ulog_import import (ARMING_STATE_NAMES, NAVIGATION_STATE_NAMES,
                                   _command_value, import_ulog)
from scripts.evaluate_ulog_trajectory import evaluate as evaluate_trajectory


REPO = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((REPO / 'reference-data' / 'manifest.json').read_text())['assets'][0]
LOG_PATH = os.environ.get('AEROTRACE_ULOG_ORACLE_PATH')


@unittest.skipUnless(LOG_PATH, 'set AEROTRACE_ULOG_ORACLE_PATH to opt in to the real-log oracle')
@unittest.skipUnless(importlib.util.find_spec('pyulog'), 'optional pyulog dependency not installed')
class PinnedLogOracleTests(unittest.TestCase):
    def test_trajectory_analysis_reports_missing_data_and_unaligned_clock(self):
        report = evaluate_trajectory(LOG_PATH)
        self.assertEqual(report['interpretation'],
                         'descriptive PX4 estimator stream metrics; not estimator error or accuracy')
        self.assertEqual(len(report['trajectory_estimates']), 1)
        trajectory = report['trajectory_estimates'][0]
        self.assertEqual(trajectory['sample_count'], 678)
        self.assertEqual(trajectory['frame'], 'px4_local_ned')
        self.assertEqual(trajectory['clock'], 'px4_boot_clock_unaligned')
        self.assertEqual(trajectory['axes']['north']['valid_sample_count'], 0)
        self.assertEqual(trajectory['axes']['east']['valid_sample_count'], 0)
        self.assertEqual(trajectory['axes']['down']['valid_sample_count'], 678)
        self.assertIsNone(trajectory['observed_3d_path_length_m'])
        self.assertEqual(trajectory['unavailable_component_counts'],
                         {'x': 678, 'y': 678, 'vx': 678, 'vy': 678})
        self.assertEqual(len(report['recorded_dropouts']), 4)

    def test_import_matches_direct_pyulog_decode(self):
        from pyulog import ULog

        path = Path(LOG_PATH)
        self.assertTrue(path.is_file(), f'AEROTRACE_ULOG_ORACLE_PATH is not a file: {path}')
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(len(raw), MANIFEST['bytes'])
        self.assertEqual(digest, MANIFEST['sha256'])

        direct = ULog(str(path), message_name_filter_list=['vehicle_local_position', 'vehicle_attitude', 'vehicle_status',
                                                            'vehicle_attitude_setpoint', 'vehicle_rates_setpoint',
                                                            'actuator_controls_0', 'actuator_outputs'])
        self.assertFalse(direct.file_corruption)
        source_sets = [d for d in direct.data_list if d.name == 'vehicle_local_position']
        imported = import_ulog(path)
        status_sets = [d for d in direct.data_list if d.name == 'vehicle_status']
        expected_events = []
        status_sample_count = 0
        for source in status_sets:
            data = source.data
            count = len(data.get('timestamp', []))
            status_sample_count += count
            for field, names in (('arming_state', ARMING_STATE_NAMES),
                                 ('nav_state', NAVIGATION_STATE_NAMES)):
                if field not in data:
                    continue
                for index in range(1, count):
                    previous, value = int(data[field][index - 1]), int(data[field][index])
                    if value != previous:
                        event = {'topic': 'vehicle_status', 'instance': int(source.multi_id),
                                 'kind': field + '_changed',
                                 'timestamp_us': int(data['timestamp'][index]),
                                 'from_code': previous, 'from_name': names.get(previous),
                                 'to_code': value, 'to_name': names.get(value)}
                        if field == 'nav_state' and 'nav_state_timestamp' in data:
                            event['state_entered_timestamp_us'] = int(data['nav_state_timestamp'][index])
                        expected_events.append(event)
        expected_events.sort(key=lambda event: event['timestamp_us'])
        self.assertEqual(imported['flight_events'], expected_events)
        self.assertEqual(len(status_sets), 1)
        self.assertEqual(status_sample_count, 294)
        self.assertEqual(sorted({int(value) for value in status_sets[0].data['arming_state']}), [0])
        self.assertEqual(sorted({int(value) for value in status_sets[0].data['nav_state']}), [0])
        self.assertEqual(imported['flight_events'], [])
        command_topics = {'vehicle_attitude_setpoint', 'vehicle_rates_setpoint',
                          'actuator_controls_0', 'actuator_outputs'}
        direct_commands = [d for d in direct.data_list if d.name in command_topics]
        self.assertEqual(len(imported['command_channels']), len(direct_commands))
        command_sample_total = 0
        for source, actual in zip(direct_commands, imported['command_channels']):
            self.assertEqual(actual['topic'], source.name)
            self.assertEqual(actual['instance'], int(source.multi_id))
            data = source.data
            fields = [field for field in data if field not in ('timestamp', 'timestamp_sample')]
            self.assertEqual(actual['fields'], fields)
            self.assertEqual(len(actual['samples']), len(data['timestamp']))
            command_sample_total += len(data['timestamp'])
            for index, sample in enumerate(actual['samples']):
                self.assertEqual(sample['timestamp_us'], int(data['timestamp'][index]))
                if 'timestamp_sample' in data:
                    self.assertEqual(sample['timestamp_sample_us'], int(data['timestamp_sample'][index]))
                for field in fields:
                    self.assertEqual(sample['fields'][field], _command_value(data[field][index]),
                                     '%s[%s] sample %s' % (source.name, field, index))
        expected_dropouts = [
            {'timestamp_us': int(item.timestamp), 'duration_ms': int(item.duration)}
            for item in direct.dropouts
        ]
        self.assertEqual(imported['dropouts'], expected_dropouts)
        self.assertEqual(imported['missing_data']['recorded_dropout_count'], len(direct.dropouts))
        self.assertEqual(imported['missing_data']['recorded_dropout_duration_ms'],
                         sum(int(item.duration) for item in direct.dropouts))
        self.assertEqual(len(imported['instances']), len(source_sets))

        selected = []
        reset_counter_changes = {}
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
            for key in reset_fields[5:]:
                if key in data:
                    reset_counter_changes[key] = sum(
                        int(data[key][index]) != int(data[key][index - 1])
                        for index in range(1, count))
                    imported_changes = sum(
                        samples[index]['reset_counters'][key] != samples[index - 1]['reset_counters'][key]
                        for index in range(1, count))
                    self.assertEqual(imported_changes, reset_counter_changes[key],
                                     '%s reset-counter transitions' % key)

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
        attitude_sets = [d for d in direct.data_list if d.name == 'vehicle_attitude']
        self.assertEqual(len(imported['attitude_instances']), len(attitude_sets))
        attitude_reset_fields = sorted({key for src in attitude_sets for key in src.data
                                        if key == 'quat_reset_counter' or key.startswith('delta_q_reset[')})
        self.assertEqual(sorted({key for dst in imported['attitude_instances'] for key in dst['reset_fields']}),
                         attitude_reset_fields)
        attitude_selected = []
        for src, dst in zip(attitude_sets, imported['attitude_instances']):
            self.assertEqual(int(dst['instance']), int(src.multi_id))
            data = src.data
            count = len(data['timestamp'])
            samples = dst['samples']
            self.assertEqual(len(samples), count)
            self.assertEqual([s['timestamp_us'] for s in samples], [int(t) for t in data['timestamp']])
            indices = sorted(set((0, count // 2, count - 1))) if count else []
            for index in indices:
                raw_q = [float(data['q[%d]' % i][index]) for i in range(4)]
                norm = math.sqrt(sum(value * value for value in raw_q))
                expected = [value / norm for value in raw_q] if norm > 1e-12 else None
                actual = samples[index]['quaternion_ned_from_frd_wxyz']
                self.assertEqual(actual is not None, expected is not None)
                if expected:
                    for actual_value, expected_value in zip(actual, expected):
                        self.assertAlmostEqual(actual_value, expected_value, places=6)
                if all('delta_q_reset[%d]' % i in data for i in range(4)):
                    expected_delta = [float(data['delta_q_reset[%d]' % i][index]) for i in range(4)]
                    self.assertEqual(samples[index]['reset']['delta_q_reset_wxyz'], expected_delta)
                if 'quat_reset_counter' in data:
                    self.assertEqual(samples[index]['reset']['quat_reset_counter'], int(data['quat_reset_counter'][index]))
                attitude_selected.append({'instance': int(src.multi_id), 'sample_index': index,
                                          'timestamp_us': int(data['timestamp'][index]),
                                          'quaternion_ned_from_frd_wxyz': actual})
        report = {
            'asset_id': MANIFEST['id'],
            'source_url': MANIFEST['url'],
            'sha256': digest,
            'bytes': len(raw),
            'decoder': 'pyulog 1.2.3',
            'topic': 'vehicle_local_position',
            'instances': len(source_sets),
            'samples': total,
            'attitude_instances': len(attitude_sets),
            'attitude_samples': sum(len(d.data['timestamp']) for d in attitude_sets),
            'vehicle_status_instances': len(status_sets),
            'vehicle_status_samples': status_sample_count,
            'vehicle_status_observed_transition_events': len(expected_events),
            'vehicle_status_arming_codes': sorted({int(value) for source in status_sets
                                                    for value in source.data.get('arming_state', [])}),
            'vehicle_status_navigation_codes': sorted({int(value) for source in status_sets
                                                    for value in source.data.get('nav_state', [])}),
            'command_topic_instances': [{'topic': d.name, 'instance': int(d.multi_id),
                                         'samples': len(d.data.get('timestamp', [])),
                                         'fields': [field for field in d.data if field not in ('timestamp', 'timestamp_sample')]}
                                        for d in direct_commands],
            'command_samples': command_sample_total,
            'attitude_reset_fields_present': attitude_reset_fields,
            'attitude_selected_checks': attitude_selected,
            'reset_fields_present': sorted({
                key for src in source_sets for key in src.data
                if key in ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading',
                           'xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                           'vz_reset_counter', 'heading_reset_counter')
            }),
            'reset_counter_changes': reset_counter_changes,
            'selected_checks': selected,
            'dropouts': imported['dropouts'],
            'dropout_count': len(direct.dropouts),
            'dropout_duration_ms': sum(int(item.duration) for item in direct.dropouts),
            'unavailable_component_counts': imported['missing_data']['unavailable_component_counts'],
            'interpretation': 'PX4 estimator outputs; source estimates, not independent ground truth',
        }
        print('ULOG_ORACLE_REPORT=' + json.dumps(report, separators=(',', ':')))


if __name__ == '__main__':
    unittest.main()
