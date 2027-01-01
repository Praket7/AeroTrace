import unittest
import json
import tempfile
from pathlib import Path

from aerotrace.native_preparation import (PreparationError, calibration_snapshot,
                                          fit_clock, paired_gazebo_clock, quaternion_rotation_wxyz, shared_gazebo_clock)
from scripts.prepare_native_calibration import main as prepare_main


class NativePreparationTests(unittest.TestCase):
    def samples(self):
        return [{'source_ns': i * 1_000_000_000,
                 'sim_time_ns': i * 1_000_000_000 + 4_000_000}
                for i in range(1, 7)]

    def test_clock_fit_and_uncertainty(self):
        result = fit_clock(self.samples())
        self.assertEqual(result['offset_ns'], 4_000_000)
        self.assertEqual(result['sample_count'], 6)
        self.assertLessEqual(result['uncertainty_ns'], 1)

    def test_rejects_sparse_duplicate_and_unstable_clocks(self):
        with self.assertRaisesRegex(PreparationError, 'five'):
            fit_clock(self.samples()[:4])
        duplicate = self.samples()
        duplicate[2] = dict(duplicate[1])
        with self.assertRaisesRegex(PreparationError, 'repeated'):
            fit_clock(duplicate)
        unstable = [{'source_ns': i * 1_000_000_000, 'sim_time_ns': i * 1_100_000_000}
                    for i in range(1, 7)]
        with self.assertRaisesRegex(PreparationError, 'rate'):
            fit_clock(unstable)

    def test_rejects_jitter_beyond_uncertainty_gate(self):
        rows = self.samples()
        rows[2]['sim_time_ns'] += 50_000_000
        with self.assertRaisesRegex(PreparationError, 'residual'):
            fit_clock(rows)

    def test_attitude_is_measured_rotation_and_bad_values_fail(self):
        self.assertEqual(quaternion_rotation_wxyz([1, 0, 0, 0]),
                         [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        with self.assertRaisesRegex(PreparationError, 'unit'):
            quaternion_rotation_wxyz([2, 0, 0, 0])

    def test_snapshot_requires_explicit_origins_and_observations(self):
        clock = fit_clock(self.samples())
        result = calibration_snapshot(attitude_wxyz=[1, 0, 0, 0],
            position_ned_m=[1.0, 2.0, -3.0], body_origin='PX4 vehicle body origin',
            ned_origin='PX4 local NED estimator origin', clock_source='gz world clock', clock=clock)
        self.assertEqual(result['velocity_transform']['translation_m'], [1.0, 2.0, -3.0])
        self.assertIn('single observed', result['snapshot_limitations'])
        with self.assertRaisesRegex(PreparationError, 'origin definitions'):
            calibration_snapshot(attitude_wxyz=[1, 0, 0, 0], position_ned_m=[0, 0, 0],
                body_origin='', ned_origin='origin', clock_source='clock', clock=clock)

    def test_shared_gazebo_clock_uses_observed_bounds_and_camera_acquisition_stamps(self):
        clocks = [i * 100 for i in range(8)]
        data = {'evidence_type': 'native_owned_sitl_observation', 'clock_domain': 'gazebo_sim_time_ns',
            'attitude_source': 'PX4_ATTITUDE_QUATERNION', 'clock_pairs': [],
            'clock_bounds': {'clock_topic': '/world/yard/clock', 'clock_message_type': 'gz.msgs.Clock',
                'first_observed_sim_time_ns': 0, 'last_observed_sim_time_ns': 700, 'sample_count': 8},
            'samples': {'gazebo_clock': [{'message_type': 'gz.msgs.Clock', 'sim_time_ns': t} for t in clocks],
                'camera': [{'message_type': 'gz.msgs.Image', 'source_clock': 'gazebo_sim_time_ns',
                    'source_time_ns': t, 'provenance': 'gazebo_transport'} for t in (100, 200, 300, 400, 500)]}}
        result = shared_gazebo_clock(data)
        self.assertEqual(result['mapping'], 'shared_clock_identity')
        self.assertEqual(result['sample_count'], 5)
        self.assertEqual(result['camera_excluded_before_clock_start_count'], 0)
        self.assertEqual(result['camera_excluded_after_clock_end_count'], 0)
        self.assertEqual(result['uncertainty_ns'], None)
        self.assertIn('unquantified', result['uncertainty_semantics'])
        for mutate, message in [
            (lambda d: d.update(clock_domain='px4_boot_ms'), 'clock'),
            (lambda d: d['samples']['camera'][-1].update(source_time_ns=701), 'fewer than five'),
            (lambda d: d['samples']['camera'][2].update(source_clock='px4_boot_ms'), 'domain'),
            (lambda d: d['samples']['camera'][2].update(source_time_ns=200), 'monotonic'),
            (lambda d: d['clock_bounds'].update(last_observed_sim_time_ns=701), 'contradict'),
        ]:
            bad = __import__('copy').deepcopy(data); mutate(bad)
            with self.assertRaisesRegex(PreparationError, message): shared_gazebo_clock(bad)

    def test_startup_transients_retain_only_observed_monotonic_intersection(self):
        camera_times = [2_968_000_000, 5_300_000_000, 5_900_000_000,
                        6_500_000_000, 7_100_000_000, 7_700_000_000, 8_100_000_000]
        clock_times = [5_120_000_000, 6_000_000_000, 7_000_000_000, 8_144_000_000]
        data = {'evidence_type': 'native_owned_sitl_observation', 'clock_domain': 'gazebo_sim_time_ns',
            'attitude_source': 'PX4_ATTITUDE_QUATERNION', 'clock_pairs': [],
            'clock_bounds': {'clock_topic': '/world/yard/clock', 'clock_message_type': 'gz.msgs.Clock',
                'first_observed_sim_time_ns': clock_times[0], 'last_observed_sim_time_ns': clock_times[-1],
                'sample_count': len(clock_times)},
            'samples': {'gazebo_clock': [{'message_type': 'gz.msgs.Clock', 'sim_time_ns': t} for t in clock_times],
                'camera': [{'message_type': 'gz.msgs.Image', 'source_clock': 'gazebo_sim_time_ns',
                    'source_time_ns': t, 'provenance': 'gazebo_transport'} for t in camera_times]}}
        result = shared_gazebo_clock(data)
        self.assertEqual(result['observed_bounds_ns'], [5_120_000_000, 8_144_000_000])
        self.assertEqual(result['sample_count'], 6)
        self.assertEqual(result['camera_input_count'], 7)
        self.assertEqual(result['camera_excluded_before_clock_start_count'], 1)
        self.assertEqual(result['camera_excluded_after_clock_end_count'], 0)
        self.assertIsNone(result['uncertainty_ns'])

        bad = __import__('copy').deepcopy(data)
        bad['samples']['gazebo_clock'] = bad['samples']['gazebo_clock'][:1]
        bad['clock_bounds']['sample_count'] = 1
        with self.assertRaisesRegex(PreparationError, 'at least two'):
            shared_gazebo_clock(bad)

    def test_native_prepare_cli_accepts_sanitized_recorder_shape(self):
        data = {'evidence_type': 'native_owned_sitl_observation', 'clock_domain': 'gazebo_sim_time_ns',
            'attitude_source': 'PX4_ATTITUDE_QUATERNION', 'clock_pairs': [],
            'clock_bounds': {'clock_topic': '/world/yard/clock', 'clock_message_type': 'gz.msgs.Clock',
                'first_observed_sim_time_ns': 0, 'last_observed_sim_time_ns': 700, 'sample_count': 8},
            'attitude_wxyz': [1, 0, 0, 0], 'position_ned_m': [1, 2, -3],
            'samples': {'gazebo_clock': [{'message_type': 'gz.msgs.Clock', 'sim_time_ns': i * 100} for i in range(8)],
                'camera': [{'message_type': 'gz.msgs.Image', 'source_clock': 'gazebo_sim_time_ns',
                    'source_time_ns': i * 100, 'provenance': 'gazebo_transport'} for i in range(1, 6)]}}
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'private.json', Path(folder) / 'calibration.json'
            source.write_text(json.dumps(data))
            self.assertEqual(prepare_main([str(source), '--output', str(output),
                '--body-origin', 'PX4 vehicle body origin', '--ned-origin', 'PX4 local NED origin']), 0)
            clock = json.loads(output.read_text())['clock']
            self.assertEqual(clock['mapping'], 'shared_clock_identity')
            self.assertEqual(clock['sample_count'], 5)
            self.assertIsNone(clock['uncertainty_ns'])

    def test_independent_clock_fit_requires_explicit_paired_event_provenance(self):
        rows = [{'pair_id': f'event-{i}', 'provenance': 'same-event hardware trigger',
            'source_clock': 'camera_hw_clock', 'target_clock': 'gazebo_sim_time_ns',
            'uncertainty_ns': 7, 'source_ns': i * 1_000_000_000,
            'sim_time_ns': i * 1_000_000_000 + 100} for i in range(1, 6)]
        data = {'evidence_type': 'native_owned_sitl_observation', 'clock_domain': 'gazebo_sim_time_ns',
            'attitude_source': 'PX4_ATTITUDE_QUATERNION', 'paired_source_clock': 'camera_hw_clock',
            'pairing_method': 'hardware trigger ID', 'clock_pairs': rows}
        result = paired_gazebo_clock(data)
        self.assertEqual(result['source_clock'], 'camera_hw_clock')
        self.assertGreaterEqual(result['uncertainty_ns'], 8)
        rows[2].pop('pair_id')
        with self.assertRaisesRegex(PreparationError, 'event identity'):
            paired_gazebo_clock(data)


if __name__ == '__main__':
    unittest.main()
