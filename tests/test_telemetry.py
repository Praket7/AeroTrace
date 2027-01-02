import json
import math
import select
import socket
import time
from pathlib import Path
import unittest

from aerotrace.telemetry import map_local_position
from aerotrace.telemetry import MavlinkTelemetryReceiver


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


class MavlinkReceiverTests(unittest.TestCase):
    def setUp(self):
        try:
            from pymavlink.dialects.v20 import common
        except ImportError:
            self.skipTest('pymavlink unavailable')
        self.common = common
        self.receiver = MavlinkTelemetryReceiver(0, dialect='common', source_system=42,
                                                 source_component=17)
        self.sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def tearDown(self):
        self.sender.close()
        self.receiver.close()

    def send_local(self, seq, *, x=1.0, stamp=1200, system=42, component=17):
        encoder = self.common.MAVLink(None, srcSystem=system, srcComponent=component)
        encoder.seq = seq
        packet = encoder.local_position_ned_encode(stamp, x, 2.0, -3.0, .1, .2, -.3).pack(encoder)
        self.sender.sendto(packet, self.receiver.address)

    def test_packet_parse_and_mapping(self):
        self.send_local(8)
        result = self.receiver.recv(timeout=1)
        self.assertEqual(result.status, 'available')
        self.assertEqual(result.sample.position_m, (1.0, 2.0, -3.0))
        self.assertEqual((result.sample.source_system, result.sample.source_component), (42, 17))
        self.assertEqual(result.sample.provenance, 'mavlink_transport')
        self.assertTrue(result.sample.arrival_utc.endswith('Z'))
        self.assertIsNotNone(result.sample.received_monotonic_s)
        self.assertGreaterEqual(result.sample.source_age_s, 0)
        self.assertEqual(self.receiver.stats.mapped_messages, 1)

    def test_zero_timeout_polls_available_loopback_datagram(self):
        self.send_local(8)
        readable, _, _ = select.select([self.receiver._socket], [], [], 1)
        self.assertTrue(readable, 'loopback packet did not arrive before the poll')
        result = self.receiver.recv(timeout=0)
        self.assertEqual(result.status, 'available')
        self.assertEqual(result.sample.position_m, (1.0, 2.0, -3.0))

    def test_zero_timeout_returns_immediately_when_socket_empty(self):
        started = time.monotonic()
        self.assertIsNone(self.receiver.recv(timeout=0))
        self.assertLess(time.monotonic() - started, .05)

    def test_fresh_quaternion_attitude_is_retained_for_visual_control(self):
        encoder = self.common.MAVLink(None, srcSystem=42, srcComponent=17)
        packet = encoder.attitude_quaternion_encode(1200, 1.0, 0.0, 0.0, 0.0,
                                                    0.0, 0.0, 0.0).pack(encoder)
        self.sender.sendto(packet, self.receiver.address)
        self.assertIsNone(self.receiver.recv(timeout=1))
        attitude = self.receiver.latest_attitude
        self.assertEqual(attitude['quaternion_wxyz'], (1.0, 0.0, 0.0, 0.0))
        self.assertEqual(attitude['time_boot_ms'], 1200)
        self.assertGreater(attitude['received_monotonic_s'], 0)

    def test_sequence_gap_duplicate_out_of_order_and_wrap(self):
        self.send_local(254, stamp=1200)
        self.assertIsNotNone(self.receiver.recv(timeout=1))
        self.send_local(1, stamp=1210)
        self.assertIsNotNone(self.receiver.recv(timeout=1))
        self.assertEqual(self.receiver.stats.sequence_gaps, 2)
        self.send_local(1)
        self.assertIsNone(self.receiver.recv(timeout=.05))
        self.assertEqual(self.receiver.stats.sequence_duplicates, 1)
        self.send_local(0)
        self.assertIsNone(self.receiver.recv(timeout=.05))
        self.assertEqual(self.receiver.stats.sequence_out_of_order, 1)

    def test_backlog_returns_newest_sample_and_bounds_drain(self):
        for seq, stamp in enumerate(range(1200, 1260, 10)):
            self.send_local(seq, stamp=stamp, x=float(seq))
        result = self.receiver.recv(timeout=1)
        self.assertEqual(result.sample.position_m[0], 5.0)
        self.assertEqual(result.sample.source_time_ms, 1250)
        self.assertEqual(self.receiver.stats.mapped_messages, 6)
        self.assertIsNone(self.receiver.recv(timeout=0))

    def test_configured_drain_limit_caps_packets_per_call(self):
        bounded = MavlinkTelemetryReceiver(0, source_system=42, source_component=17,
                                           max_drain_packets=2)
        try:
            encoder = self.common.MAVLink(None, srcSystem=42, srcComponent=17)
            for seq, stamp in enumerate((1200, 1210, 1220, 1230, 1240)):
                encoder.seq = seq
                packet = encoder.local_position_ned_encode(stamp, float(seq), 2.0, -3.0,
                                                           .1, .2, -.3).pack(encoder)
                self.sender.sendto(packet, bounded.address)
            first = bounded.recv(timeout=1)
            self.assertIsNone(first)  # more queued data: do not return an older batch as live
            self.assertEqual(bounded.stats.datagrams, 2)
            second = bounded.recv(timeout=0)
            self.assertIsNone(second)
            self.assertEqual(bounded.stats.datagrams, 4)
            final = bounded.recv(timeout=0)
            self.assertEqual(final.sample.position_m[0], 4.0)
        finally:
            bounded.close()

    def test_repeated_and_delayed_source_timestamps_are_not_returned_as_live(self):
        self.send_local(1, stamp=1200)
        self.assertIsNotNone(self.receiver.recv(timeout=1))
        self.send_local(2, stamp=1200)
        self.assertIsNone(self.receiver.recv(timeout=1))
        # Source time advancing far less than receiver time means this sample
        # sat in a queue and is beyond the declared source-age bound.
        time.sleep(1.05)
        self.send_local(3, stamp=1210)
        self.assertIsNone(self.receiver.recv(timeout=1))

    def test_unpaced_mode_accepts_slow_sim_but_preserves_monotonic_and_arrival_checks(self):
        receiver = MavlinkTelemetryReceiver(0, unpaced_sitl=True, source_system=42,
                                            source_component=17)
        try:
            encoder = self.common.MAVLink(None, srcSystem=42, srcComponent=17)
            encoder.seq = 1
            self.sender.sendto(encoder.local_position_ned_encode(1200, 1, 2, -3, .1, .2, -.3).pack(encoder), receiver.address)
            self.assertTrue(select.select([receiver._socket], [], [], 1)[0])
            first = receiver.recv(timeout=1)
            self.assertEqual(first.status, 'available')
            self.assertIsNone(first.sample.source_age_s)
            time.sleep(1.05)
            encoder.seq = 2
            self.sender.sendto(encoder.local_position_ned_encode(1210, 1, 2, -3, .1, .2, -.3).pack(encoder), receiver.address)
            self.assertTrue(select.select([receiver._socket], [], [], 1)[0])
            second = receiver.recv(timeout=1)
            self.assertEqual(second.status, 'available')
            self.assertIsNone(second.sample.source_age_s)
            self.send_local(3, stamp=1200)
            self.assertIsNone(receiver.recv(timeout=.1))
            self.assertEqual(receiver.stats.mapped_messages, 2)
        finally:
            receiver.close()

    def test_unpaced_mode_rejects_sequence_out_of_order(self):
        receiver = MavlinkTelemetryReceiver(0, unpaced_sitl=True, source_system=42,
                                            source_component=17)
        try:
            encoder = self.common.MAVLink(None, srcSystem=42, srcComponent=17)
            encoder.seq = 5
            self.sender.sendto(encoder.local_position_ned_encode(1200, 1, 2, -3, .1, .2, -.3).pack(encoder), receiver.address)
            self.assertTrue(select.select([receiver._socket], [], [], 1)[0])
            self.assertIsNotNone(receiver.recv(timeout=1))
            encoder.seq = 4
            self.sender.sendto(encoder.local_position_ned_encode(1210, 1, 2, -3, .1, .2, -.3).pack(encoder), receiver.address)
            self.assertIsNone(receiver.recv(timeout=.1))
            self.assertEqual(receiver.stats.sequence_out_of_order, 1)
        finally:
            receiver.close()
    def test_malformed_and_foreign_packets(self):
        self.sender.sendto(b'not mavlink', self.receiver.address)
        self.sender.sendto(bytes(281), self.receiver.address)
        self.send_local(4, system=43)
        self.assertIsNone(self.receiver.recv(timeout=.1))
        self.assertGreaterEqual(self.receiver.stats.malformed_packets, 1)
        self.assertEqual(self.receiver.stats.foreign_sources, 1)

    def test_loopback_and_explicit_dialect_are_enforced(self):
        for kwargs in ({'bind_host': '0.0.0.0'}, {'dialect': 'no_such_dialect'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                MavlinkTelemetryReceiver(0, **kwargs)


if __name__ == '__main__':
    unittest.main()
