import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from aerotrace.native_observation import (JsonTopicReader, NativeMavlinkReader,
    NativeObservationRecorder, clock_ns)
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
            self.assertEqual(result['clock_pairs'], [])
            self.assertEqual(result['clock_bounds']['sample_count'], 7)
            self.assertIn('no independent', result['pairing_note'])
            self.assertEqual(result['clock_domain'], 'gazebo_sim_time_ns')
            self.assertTrue(owner.closed)
            self.assertTrue((Path(d) / 'private.json').is_file())

    def test_rejects_missing_mavlink_type_and_closes_owner(self):
        with tempfile.TemporaryDirectory() as d:
            owner = FakeOwner()
            recorder = NativeObservationRecorder(owner, FakeCamera([self.frame(i) for i in range(1, 7)]),
                FakeStream([{'sim': {'sec': 0, 'nsec': i}} for i in range(1, 8)]),
                FakeStream([{'message_type': 'LOCAL_POSITION_NED'}]), Path(d) / 'raw.json',
                monotonic=iter([0] + [i / 100 for i in range(1, 100)]).__next__,
                sleep=lambda _: None, readiness_timeout_s=.5)
            with self.assertRaisesRegex(TimeoutError, 'ATTITUDE_QUATERNION'):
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

    def test_mavlink_drain_caps_continuous_input_and_preserves_parser_use(self):
        class BusySocket:
            def __init__(self): self.count = 0
            def recvfrom(self, _size):
                self.count += 1
                return b'packet', ('127.0.0.1', 14555)
        class Message:
            def get_type(self): return 'HEARTBEAT'
            def get_srcSystem(self): return 1
            def get_srcComponent(self): return 1
        class Parser:
            def __init__(self): self.count = 0
            def parse_buffer(self, _packet): self.count += 1; return [Message()]
        reader = NativeMavlinkReader.__new__(NativeMavlinkReader)
        reader.sock = BusySocket(); reader.parser = Parser()
        reader.source_system = reader.source_component = 1
        reader.max_datagrams_per_call = 7; reader.max_drain_seconds = 10
        self.assertEqual(reader.receive_available(), [])
        self.assertEqual(reader.sock.count, 7)
        self.assertEqual(reader.parser.count, 7)
        self.assertEqual(reader.receive_available(), [])
        self.assertEqual(reader.sock.count, 14)

    def test_json_reader_drain_has_a_fixed_budget_with_live_producer(self):
        class ReplenishingQueue:
            maxsize = 4
            def __init__(self): self.reads = 0
            def get_nowait(self):
                self.reads += 1
                if self.reads > self.maxsize: raise AssertionError('unbounded queue drain')
                return self.reads
        reader = JsonTopicReader('/clock', 'Clock')
        reader.queue = ReplenishingQueue()
        self.assertEqual(reader.receive_available(), [1, 2, 3, 4])

    def test_capture_deadline_progresses_during_continuous_mavlink_input(self):
        class ContinuousTelemetry:
            def start(self): pass
            def close(self): pass
            def receive_available(self):
                return [{'message_type': 'ATTITUDE_QUATERNION', 'quaternion_wxyz': [1, 0, 0, 0],
                         'source_time_ms': 1},
                        {'message_type': 'LOCAL_POSITION_NED', 'position_m': [0, 0, 0],
                         'source_time_ms': 1}]
        telemetry = ContinuousTelemetry()
        with tempfile.TemporaryDirectory() as directory:
            recorder = NativeObservationRecorder(FakeOwner(), FakeCamera([self.frame(1)]),
                FakeStream([{'sim': {'sec': 0, 'nsec': 1}}]), telemetry,
                Path(directory) / 'continuous.json')
            started = time.monotonic()
            recorder.run(.1)
            elapsed = time.monotonic() - started
        self.assertLess(elapsed, .5)

    def test_delayed_camera_clock_and_telemetry_start_duration_after_ready(self):
        class Delayed(FakeStream):
            def __init__(self, sequence): self.sequence = iter(sequence); self.started = False
            def receive_available(self): return next(self.sequence)
        camera = FakeCamera([None, self.frame(1), self.frame(2), self.frame(3), self.frame(4), self.frame(5), self.frame(6)])
        clock = Delayed([[], [{'sim': {'sec': 0, 'nsec': 1}}], [{'sim': {'sec': 0, 'nsec': 2}}],
                         [{'sim': {'sec': 0, 'nsec': 3}}], [{'sim': {'sec': 0, 'nsec': 4}}],
                         [{'sim': {'sec': 0, 'nsec': 5}}], [{'sim': {'sec': 0, 'nsec': 6}}]])
        telemetry = Delayed([[], [], [{'message_type': 'ATTITUDE_QUATERNION', 'quaternion_wxyz': [1, 0, 0, 0]},
                                      {'message_type': 'LOCAL_POSITION_NED', 'position_m': [1, 2, 3]}]] + [[]] * 8)
        ticks = iter([0, 0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0, 1.1, 1.2, 1.3])
        with tempfile.TemporaryDirectory() as d:
            rec = NativeObservationRecorder(FakeOwner(), camera, clock, telemetry, Path(d) / 'e.json',
                monotonic=lambda: next(ticks), sleep=lambda _: None, readiness_timeout_s=2)
            self.assertEqual(rec.run(.5)['samples']['camera'][0]['source_time_ns'], 1)

    def test_topic_reader_retries_delayed_advertisement_and_checks_type(self):
        topic_info = 'Publishers [Address, Message Type]:\n  tcp://localhost, gz.msgs.Clock\nSubscribers [Address, Message Type]:\n'
        replies = iter([SimpleNamespace(returncode=1, stdout='', stderr='not ready'),
                        SimpleNamespace(returncode=0, stdout=topic_info, stderr='')])
        launched = []
        class Tick:
            value = 0
            def __call__(self): self.value += .01; return self.value
        reader = JsonTopicReader('/world/default/clock', 'gz.msgs.Clock',
            run=lambda *a, **k: next(replies), popen=lambda *a, **k: launched.append(a) or SimpleNamespace(stdout=[], poll=lambda: None),
            monotonic=Tick(), sleep=lambda _: None)
        reader.start(timeout=1)
        self.assertEqual(len(launched), 1)
        class FastTick:
            value = 0
            def __call__(self): self.value += .3; return self.value
        wrong = JsonTopicReader('/world/default/clock', 'gz.msgs.Clock',
            run=lambda *a, **k: SimpleNamespace(returncode=0, stdout=topic_info.replace('gz.msgs.Clock', 'gz.msgs.StringMsg'), stderr=''),
            monotonic=FastTick(), sleep=lambda _: None)
        with self.assertRaisesRegex(TimeoutError, 'gz.msgs.Clock'):
            wrong.start(timeout=1)


if __name__ == '__main__':
    unittest.main()
