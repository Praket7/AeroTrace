import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aerotrace.native_observation import NativeObservationRecorder, clock_ns
from aerotrace.native_preparation import fit_clock


class FakeOwner:
    partition = 'unit-test-partition'
    def __init__(self): self.closed = False
    def start(self): pass
    def close(self): self.closed = True


class FakeCamera:
    def __init__(self, rows): self.rows = list(rows)
    def start(self): pass
    def receive(self, timeout=0): return self.rows.pop(0) if self.rows else None
    def close(self): pass


class FakeStream:
    def __init__(self, rows): self.rows = list(rows)
    def start(self): pass
    def receive_available(self): rows, self.rows = self.rows, []; return rows
    def close(self): pass


class NativeObservationTests(unittest.TestCase):
    def frame(self, n):
        return SimpleNamespace(topic='/cam', source_time_ns=n, source_clock='gazebo_sim_time_ns',
            arrival_utc='2027-01-01T00:00:00Z', frame_id=f'f{n}', width_px=1, height_px=1,
            step_bytes=1, encoding='mono8', data=b'\x01', provenance='gazebo_transport')

    def test_capture_writes_only_observed_samples_and_same_domain_pairs(self):
        with tempfile.TemporaryDirectory() as d:
            ticks = iter([0, 0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
            owner = FakeOwner()
            recorder = NativeObservationRecorder(owner, FakeCamera([self.frame(i) for i in range(1, 7)]),
                FakeStream([{'sim': {'sec': 0, 'nsec': i}} for i in range(1, 8)]),
                FakeStream([{'message_type': 'ATTITUDE_QUATERNION', 'quaternion_wxyz': [1, 0, 0, 0]},
                            {'message_type': 'LOCAL_POSITION_NED', 'position_m': [1, 2, 3]}]), Path(d) / 'private.json',
                monotonic=lambda: next(ticks), utc=lambda: '2027-01-01T00:00:00Z')
            result = recorder.run(0.5)
            self.assertEqual(len(result['clock_pairs']), 5)
            self.assertEqual(result['clock_pairs'][0]['source_ns'], 1)
            self.assertEqual(result['clock_domain'], 'gazebo_sim_time_ns')
            self.assertTrue(owner.closed)
            self.assertTrue((Path(d) / 'private.json').is_file())

    def test_rejects_missing_mavlink_type_and_closes_owner(self):
        with tempfile.TemporaryDirectory() as d:
            owner = FakeOwner()
            recorder = NativeObservationRecorder(owner, FakeCamera([self.frame(i) for i in range(1, 7)]),
                FakeStream([{'sim': {'sec': 0, 'nsec': i}} for i in range(1, 8)]),
                FakeStream([{'message_type': 'LOCAL_POSITION_NED'}]), Path(d) / 'raw.json',
                monotonic=iter([0, 0, .1, .2, .3, .4, .5, .6]).__next__)
            with self.assertRaisesRegex(ValueError, 'ATTITUDE_QUATERNION'):
                recorder.run(.5)
            self.assertTrue(owner.closed)
            self.assertFalse((Path(d) / 'raw.json').exists())

    def test_clock_message_parser_and_affine_fit(self):
        self.assertEqual(clock_ns({'sim': {'sec': 2, 'nsec': 3}}), 2_000_000_003)
        samples = [{'source_ns': i * 1_000_000_000, 'sim_time_ns': round(i * 1_000_100_000)}
                   for i in range(5)]
        fit = fit_clock(samples)
        self.assertAlmostEqual(fit['slope'], 1.0001)
        self.assertEqual(fit['offset_ns'], 0)


if __name__ == '__main__':
    unittest.main()
