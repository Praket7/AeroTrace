import unittest
import socket
import threading
from unittest.mock import patch

from aerotrace.sitl_control import LOCAL_ENDPOINT, SITL_ENDPOINT, open_control_transport


class SITLControlTests(unittest.TestCase):
    @patch('aerotrace.sitl_control.socket.socket')
    def test_fixed_loopback_socket(self, socket_factory):
        sock = open_control_transport()
        self.assertIs(sock, socket_factory.return_value)
        sock.bind.assert_called_once_with(LOCAL_ENDPOINT)
        sock.connect.assert_called_once_with(SITL_ENDPOINT)

    @patch('aerotrace.sitl_control.socket.socket')
    def test_unsupported_endpoints_rejected_before_socket_creation(self, socket_factory):
        for endpoint in [('192.168.1.2', 14580), ('0.0.0.0', 14580),
                         ('localhost', 14580), ('127.0.0.2', 14580),
                         ('::1', 14580), ('127.0.0.1', 14540),
                         ('127.0.0.1', '14580'), ['127.0.0.1', 14580],
                         None, 'udp:127.0.0.1:14580', ()]:
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    open_control_transport(endpoint)
        socket_factory.assert_not_called()

    @patch('aerotrace.sitl_control.socket.socket')
    def test_failure_closes_socket_without_fallback(self, socket_factory):
        sock = socket_factory.return_value
        sock.connect.side_effect = OSError('unavailable')
        with self.assertRaises(OSError):
            open_control_transport()
        sock.close.assert_called_once_with()
        sock.connect.assert_called_once_with(SITL_ENDPOINT)


class SetpointLifecycleTests(unittest.TestCase):
    def prime(self):
        from aerotrace.sitl_control import SetpointLifecycle
        lifecycle = SetpointLifecycle()
        for t in (0, .2, .4, .6, .8, 1.0, 1.2):
            lifecycle.sent_setpoint(t)
        self.assertTrue(lifecycle.request_offboard(1.2))
        return lifecycle

    def test_ack_and_reported_mode_both_required(self):
        lifecycle = self.prime()
        lifecycle.acknowledge(1.3, 'other', 'accepted')
        lifecycle.observe_mode(1.3, True)
        self.assertEqual(lifecycle.state, 'awaiting_mode')
        lifecycle.acknowledge(1.4, 'set_mode', 'accepted')
        self.assertEqual(lifecycle.state, 'active')
        lifecycle.observe_mode(1.5, False)
        self.assertEqual(lifecycle.events[-1][1], 'offboard_lost')

    def test_rejection_timeout_and_gap_are_terminal(self):
        lifecycle = self.prime()
        lifecycle.acknowledge(1.3, 'set_mode', 'denied')
        lifecycle.acknowledge(1.4, 'set_mode', 'accepted')
        self.assertEqual(lifecycle.state, 'failed')
        self.assertEqual(lifecycle.events[-1][1], 'mode_rejected')
        lifecycle = self.prime()
        for t in (1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8, 3.0):
            lifecycle.sent_setpoint(t)
        lifecycle.tick(3.2)
        self.assertEqual(lifecycle.events[-1][1], 'mode_timeout')
        lifecycle = self.prime()
        lifecycle.sent_setpoint(1.7)
        self.assertEqual(lifecycle.events[-1][1], 'setpoint_gap')

    def test_priming_and_clock_validation(self):
        from aerotrace.sitl_control import SetpointLifecycle
        lifecycle = SetpointLifecycle()
        lifecycle.sent_setpoint(0)
        self.assertFalse(lifecycle.request_offboard(.2))
        with self.assertRaises(ValueError):
            lifecycle.tick(-1)
        with self.assertRaises(ValueError):
            lifecycle.tick(float('nan'))


class MissionLauncherTests(unittest.TestCase):
    class FakeTransport:
        def __init__(self, replies=()):
            self.replies = list(replies)
            self.sent = []
            self.closed = False
            self.timeout = None

        def send(self, data):
            self.sent.append(data)

        def recv(self, _size):
            if not self.replies:
                import socket
                raise socket.timeout()
            return self.replies.pop(0)

        def settimeout(self, value):
            self.timeout = value

        def getsockname(self):
            return ('127.0.0.1', 14540)

        def getpeername(self):
            return ('127.0.0.1', 14580)

        def close(self):
            self.closed = True

    @staticmethod
    def ack(command, result):
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        return mavlink.MAVLink_command_ack_message(command, result).pack(encoder)

    def test_matching_accepted_ack_and_mission_transition(self):
        from aerotrace.mission_state import MissionEvent, MissionState
        from aerotrace.sitl_control import MissionLauncher
        transport = self.FakeTransport((
            self.ack(400, 0),  # unrelated command ACK is ignored
            self.ack(176, 0),  # MAV_CMD_DO_SET_MODE
        ))
        with MissionLauncher(transport) as launcher:
            self.assertEqual(launcher.enter_offboard(), 'offboard_requested')
            self.assertEqual(len(transport.sent), 1)
            self.assertEqual(launcher.transition(MissionEvent.TARGET_ACQUIRED), MissionState.APPROACH)
        self.assertTrue(transport.closed)

    def test_land_handoff_requires_matching_ack_and_observes_auto_land(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        auto_land = mavlink.MAVLink_heartbeat_message(
            mavlink.MAV_TYPE_QUADROTOR, mavlink.MAV_AUTOPILOT_PX4, 0, (6 << 24) | (4 << 16),
            mavlink.MAV_STATE_ACTIVE, 3)
        transport = self.FakeTransport((self.ack(mavlink.MAV_CMD_NAV_LAND, 0),
                                        auto_land.pack(encoder)))
        with MissionLauncher(transport) as launcher:
            self.assertEqual(launcher.request_land(), 'land_accepted')
            command = mavlink.MAVLink(None).parse_buffer(transport.sent[0])[0]
            self.assertEqual(command.command, mavlink.MAV_CMD_NAV_LAND)
            self.assertEqual(launcher.poll_reported_land()['mode'], 'auto_land')

        denied = self.FakeTransport((self.ack(mavlink.MAV_CMD_NAV_LAND,
                                              mavlink.MAV_RESULT_DENIED),))
        with MissionLauncher(denied) as launcher:
            with self.assertRaisesRegex(RuntimeError, 'rejected NAV_LAND'):
                launcher.request_land()

    def test_land_mode_observation_ignores_other_mode(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        heartbeat = mavlink.MAVLink_heartbeat_message(
            mavlink.MAV_TYPE_QUADROTOR, mavlink.MAV_AUTOPILOT_PX4, 0, 6 << 16,
            mavlink.MAV_STATE_ACTIVE, 3)
        with MissionLauncher(self.FakeTransport((heartbeat.pack(encoder),))) as launcher:
            self.assertIsNone(launcher.poll_reported_land())

    def test_lost_land_mode_heartbeat_is_bounded(self):
        from aerotrace.sitl_control import MissionLauncher
        with MissionLauncher(self.FakeTransport()) as launcher:
            self.assertIsNone(launcher.poll_reported_land(timeout=0.01))

    def test_failsafe_status_during_land_handoff_is_reported(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        status = mavlink.MAVLink_statustext_message(mavlink.MAV_SEVERITY_WARNING,
                                                     b'Failsafe activated')
        with MissionLauncher(self.FakeTransport((status.pack(encoder),))) as launcher:
            with self.assertRaisesRegex(RuntimeError, 'failsafe during Land handoff'):
                launcher.poll_reported_land()

    def test_sustained_unrelated_traffic_does_not_block_matching_ack_or_estimator(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        noise = mavlink.MAVLink_sys_status_message(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        flags = (mavlink.ESTIMATOR_ATTITUDE | mavlink.ESTIMATOR_VELOCITY_HORIZ |
                 mavlink.ESTIMATOR_VELOCITY_VERT | mavlink.ESTIMATOR_POS_HORIZ_REL |
                 mavlink.ESTIMATOR_POS_VERT_ABS)
        burst = b''.join(noise.pack(encoder) for _ in range(700))
        burst += self.ack(400, mavlink.MAV_RESULT_ACCEPTED)
        burst += self.ack(176, mavlink.MAV_RESULT_ACCEPTED)
        burst += self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED) * 2
        burst += mavlink.MAVLink_local_position_ned_message(300, 1, 2, -3, .1, .2, .3).pack(encoder)
        burst += mavlink.MAVLink_estimator_status_message(300, flags, 0, 0, 0, 0, 0, 0, 0, 0).pack(encoder)
        packets = [burst]
        with MissionLauncher(self.FakeTransport(packets)) as launcher:
            self.assertEqual(launcher.enter_offboard(), 'offboard_requested')
            readiness = launcher.wait_prearm_readiness((1, 2, -3), timeout=1)
            self.assertEqual(readiness['estimator_flags'], flags)
            self.assertEqual(launcher.discarded_packets, 700)
            self.assertEqual(launcher.discarded_by_type, {'SYS_STATUS': 700})

    def test_ack_overflow_fails_explicitly_instead_of_dropping(self):
        from aerotrace.sitl_control import MissionLauncher
        with MissionLauncher(self.FakeTransport()) as launcher:
            for _ in range(64):
                launcher._dispatch(type('Ack', (), {'get_type': lambda self: 'COMMAND_ACK'})())
            with self.assertRaisesRegex(RuntimeError, 'refusing to lose acknowledgments'):
                launcher._dispatch(type('Ack', (), {'get_type': lambda self: 'COMMAND_ACK'})())

    def test_wait_valid_heartbeat_rejects_wrong_source_and_autopilot(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        packets = []
        for system, component, autopilot in ((2, 1, mavlink.MAV_AUTOPILOT_PX4),
                                             (1, 2, mavlink.MAV_AUTOPILOT_PX4),
                                             (1, 1, mavlink.MAV_AUTOPILOT_INVALID),
                                             (1, 1, mavlink.MAV_AUTOPILOT_PX4)):
            encoder = mavlink.MAVLink(None, srcSystem=system, srcComponent=component)
            packets.append(mavlink.MAVLink_heartbeat_message(
                mavlink.MAV_TYPE_QUADROTOR, autopilot, 0, 0, mavlink.MAV_STATE_ACTIVE, 3).pack(encoder))
        transport = self.FakeTransport(packets)
        with MissionLauncher(transport) as launcher:
            self.assertEqual(launcher.wait_valid_heartbeat(timeout=1), 'px4_heartbeat_valid')
            self.assertEqual(transport.sent, [])

    def test_gcs_heartbeat_identity_and_prearm_readiness_gate(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        flags = (mavlink.ESTIMATOR_ATTITUDE | mavlink.ESTIMATOR_VELOCITY_HORIZ |
                 mavlink.ESTIMATOR_VELOCITY_VERT | mavlink.ESTIMATOR_POS_HORIZ_REL |
                 mavlink.ESTIMATOR_POS_VERT_ABS)
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        status = mavlink.MAVLink_estimator_status_message(100, flags, 0, 0, 0, 0, 0, 0, 0, 0)
        position = mavlink.MAVLink_local_position_ned_message(120, 1, 2, -3, .1, .2, .3)
        interval_ack = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED)
        unrelated = mavlink.MAVLink_heartbeat_message(
            mavlink.MAV_TYPE_GCS, mavlink.MAV_AUTOPILOT_INVALID, 0, 0, mavlink.MAV_STATE_ACTIVE, 3)
        transport = self.FakeTransport((unrelated.pack(encoder), self.ack(176, 0), interval_ack,
                                        interval_ack, position.pack(encoder), status.pack(encoder)))
        launcher = MissionLauncher(transport)
        launcher.start_gcs_heartbeat()
        readiness = launcher.wait_prearm_readiness((1.0, 2.0, -3.0), timeout=1)
        self.assertEqual(readiness['estimator_flags'], flags)
        self.assertEqual(readiness['position_m'], [1.0, 2.0, -3.0])
        for actual, expected in zip(readiness['velocity_m_s'], [.1, .2, .3]):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertEqual(readiness['source_system'], 1)
        self.assertEqual(readiness['time_boot_ms'], 120)
        self.assertEqual([packet.get_type() for packet in launcher._rx_acks], ['COMMAND_ACK'])
        self.assertIn((1, 1, 'HEARTBEAT'), launcher._rx_state)
        launcher.close()
        commands = [packet for raw in transport.sent
                    for packet in (mavlink.MAVLink(None).parse_buffer(raw) or [])
                    if packet.get_type() == 'COMMAND_LONG']
        self.assertEqual([command.param1 for command in commands], [32, 230])
        self.assertEqual([command.param2 for command in commands], [50_000, 50_000])
        parser = mavlink.MAVLink(None)
        heartbeat = parser.parse_buffer(transport.sent[0])[0]
        self.assertEqual((heartbeat.get_header().srcSystem, heartbeat.get_header().srcComponent), (255, 190))
        self.assertEqual(heartbeat.type, mavlink.MAV_TYPE_GCS)

    def test_gcs_heartbeat_retries_startup_and_persistent_failure_is_bounded(self):
        from aerotrace.sitl_control import MissionLauncher
        from unittest.mock import Mock
        transport = self.FakeTransport()
        transport.send = Mock(side_effect=[OSError('connection refused'), None])
        launcher = MissionLauncher(transport)
        launcher.start_gcs_heartbeat(interval_s=5, startup_timeout_s=.2)
        self.assertEqual(transport.send.call_count, 2)
        self.assertEqual(launcher.require_recent_gcs_heartbeat()['status'], 'recent_local_send')
        launcher.close()

        failed = self.FakeTransport()
        failed.send = Mock(side_effect=OSError('connection refused'))
        launcher = MissionLauncher(failed)
        with self.assertRaisesRegex(RuntimeError, 'startup failed after bounded retries'):
            launcher.start_gcs_heartbeat(interval_s=5, startup_timeout_s=.02)
        launcher.close()
        self.assertTrue(failed.closed)

    def test_gcs_heartbeat_thread_failure_is_surfaced_and_cleanup_stops_it(self):
        from aerotrace.sitl_control import MissionLauncher
        from unittest.mock import Mock
        transport = self.FakeTransport()
        transport.send = Mock(side_effect=[None, OSError('connection refused')])
        launcher = MissionLauncher(transport)
        launcher.start_gcs_heartbeat(interval_s=.2, startup_timeout_s=.1)
        self.assertTrue(launcher._heartbeat_stop.wait(.5))
        with self.assertRaisesRegex(RuntimeError, 'heartbeat thread failed'):
            launcher.require_recent_gcs_heartbeat()
        launcher.close()
        self.assertTrue(transport.closed)
        self.assertFalse(launcher._heartbeat_thread.is_alive())

    def test_prearm_readiness_timeout_and_invalid_position_do_not_arm(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        ack = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED)
        transport = self.FakeTransport((ack, ack))
        with MissionLauncher(transport, ack_timeout=.01) as launcher:
            with self.assertRaisesRegex(ValueError, 'finite LOCAL_POSITION_NED'):
                launcher.wait_prearm_readiness((float('nan'), 0, 0), timeout=.01)
            self.assertEqual(transport.sent, [])
            with self.assertRaisesRegex(TimeoutError, 'estimator flags missing'):
                launcher.wait_prearm_readiness((0, 0, 0), timeout=.01)
            self.assertEqual(len(transport.sent), 2)

    def test_prearm_rejects_bad_flags_and_interval_request_failure(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        ack = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED)
        bad_flags = (mavlink.ESTIMATOR_ATTITUDE | mavlink.ESTIMATOR_VELOCITY_HORIZ |
                     mavlink.ESTIMATOR_VELOCITY_VERT | mavlink.ESTIMATOR_POS_VERT_AGL)
        position = mavlink.MAVLink_local_position_ned_message(100, 0, 0, 0, 0, 0, 0)
        status = mavlink.MAVLink_estimator_status_message(100, bad_flags, 0, 0, 0, 0, 0, 0, 0, 0)
        transport = self.FakeTransport((ack, ack, position.pack(encoder), status.pack(encoder)))
        with MissionLauncher(transport) as launcher:
            with self.assertRaisesRegex(TimeoutError, 'horizontal position flag missing=True'):
                launcher.wait_prearm_readiness((0, 0, 0), timeout=.01)
            self.assertEqual(len(transport.sent), 2)

        denied = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_DENIED)
        transport = self.FakeTransport((denied,))
        with MissionLauncher(transport) as launcher:
            with self.assertRaisesRegex(RuntimeError, 'rejected message interval request'):
                launcher.wait_prearm_readiness((0, 0, 0), timeout=.1)
            self.assertEqual(len(transport.sent), 1)

    def test_interval_request_encodes_supported_local_parameters_and_matches_px4_ack(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink

        wrong_source_encoder = mavlink.MAVLink(None, srcSystem=2, srcComponent=1)
        wrong_source_ack = mavlink.MAVLink_command_ack_message(
            mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED
        ).pack(wrong_source_encoder)
        unrelated_ack = self.ack(176, mavlink.MAV_RESULT_ACCEPTED)
        matching_ack = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED)
        transport = self.FakeTransport((wrong_source_ack, unrelated_ack, matching_ack))
        with MissionLauncher(transport) as launcher:
            launcher._request_message_interval(mavlink, mavlink.MAVLINK_MSG_ID_LOCAL_POSITION_NED,
                                               launcher._clock() + 1)

        parser = mavlink.MAVLink(None)
        encoded = [packet for raw in transport.sent for packet in parser.parse_buffer(raw)]
        self.assertEqual(len(encoded), 1)
        request = encoded[0]
        self.assertEqual(request.get_type(), 'COMMAND_LONG')
        self.assertEqual((request.target_system, request.target_component), (1, 1))
        self.assertEqual(request.command, mavlink.MAV_CMD_SET_MESSAGE_INTERVAL)
        self.assertEqual((request.param1, request.param2),
                         (mavlink.MAVLINK_MSG_ID_LOCAL_POSITION_NED, 50_000))
        self.assertEqual((request.param3, request.param4, request.param5, request.param6,
                          request.param7), (0, 0, 0, 0, 0))

    def test_interval_request_for_estimator_status_preserves_px4_rejection(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink

        denied = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_UNSUPPORTED)
        transport = self.FakeTransport((denied,))
        with MissionLauncher(transport) as launcher:
            with self.assertRaisesRegex(RuntimeError, 'rejected message interval request for 230'):
                launcher._request_message_interval(mavlink, mavlink.MAVLINK_MSG_ID_ESTIMATOR_STATUS,
                                                   launcher._clock() + 1)
        request = mavlink.MAVLink(None).parse_buffer(transport.sent[0])[0]
        self.assertEqual(request.param1, mavlink.MAVLINK_MSG_ID_ESTIMATOR_STATUS)
        self.assertEqual((request.param3, request.param4, request.param7), (0, 0, 0))

    def test_landed_state_requests_supported_rate_and_requires_fresh_px4_state(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        ack = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_ACCEPTED)
        grounded = mavlink.MAVLink_extended_sys_state_message(0, mavlink.MAV_LANDED_STATE_ON_GROUND)
        transport = self.FakeTransport((ack, grounded.pack(encoder)))
        with MissionLauncher(transport) as launcher:
            launcher.request_landed_state()
            request = mavlink.MAVLink(None).parse_buffer(transport.sent[0])[0]
            self.assertEqual((request.param1, request.param2),
                             (mavlink.MAVLINK_MSG_ID_EXTENDED_SYS_STATE, 50_000))
            self.assertEqual(launcher.poll_landed_state()['landed_state'], mavlink.MAV_LANDED_STATE_ON_GROUND)

        empty = self.FakeTransport()
        with MissionLauncher(empty) as launcher:
            self.assertIsNone(launcher.poll_landed_state(timeout_s=0))

        denied = self.ack(mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, mavlink.MAV_RESULT_DENIED)
        with MissionLauncher(self.FakeTransport((denied,))) as launcher:
            with self.assertRaisesRegex(RuntimeError, 'rejected message interval request for 245'):
                launcher.request_landed_state()

    def test_heartbeat_timeout_occurs_before_any_setpoint_send(self):
        from aerotrace.sitl_control import MissionLauncher
        transport = self.FakeTransport()
        with MissionLauncher(transport, ack_timeout=.01) as launcher:
            with self.assertRaisesRegex(TimeoutError, 'PX4 heartbeat'):
                launcher.wait_valid_heartbeat(timeout=.01)
            self.assertEqual(transport.sent, [])

    def test_real_loopback_control_ack_and_telemetry_use_separate_sockets(self):
        """Exercise only local UDP endpoints; no SITL or physical endpoint is used."""
        from aerotrace.sitl_control import MissionLauncher, open_control_transport
        from aerotrace.telemetry import MavlinkTelemetryReceiver
        from pymavlink.dialects.v20 import common as mavlink

        telemetry = None
        simulator = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        control = None
        try:
            simulator.bind(('127.0.0.1', 14580))
            simulator.settimeout(1.0)
            telemetry = MavlinkTelemetryReceiver(14550, source_system=1, source_component=1)
            control = open_control_transport()
        except OSError as exc:
            for item in (simulator, sender, control):
                if item is not None:
                    item.close()
            if telemetry is not None:
                telemetry.close()
            self.skipTest(f'loopback UDP unavailable in this environment: {exc}')

        def acknowledge():
            request, client = simulator.recvfrom(4096)
            self.assertTrue(request)
            encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
            simulator.sendto(mavlink.MAVLink_command_ack_message(176, 0).pack(encoder), client)

        thread = threading.Thread(target=acknowledge, daemon=True)
        thread.start()
        telemetry_encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        telemetry_packet = mavlink.MAVLink_local_position_ned_message(
            20, 1.0, 2.0, -3.0, 0.1, 0.2, 0.3).pack(telemetry_encoder)
        sender.sendto(telemetry_packet, ('127.0.0.1', 14550))
        try:
            with MissionLauncher(control, ack_timeout=1.0) as launcher:
                self.assertEqual(launcher.enter_offboard(), 'offboard_requested')
            sample = telemetry.recv(timeout=1.0)
            self.assertIsNotNone(sample)
            self.assertEqual(sample.status, 'available')
            self.assertEqual(sample.sample.position_m, (1.0, 2.0, -3.0))
            self.assertNotEqual(telemetry.address[1], 14540)
            thread.join(timeout=1.0)
            self.assertFalse(thread.is_alive())
        finally:
            telemetry.close()
            simulator.close()
            sender.close()

    def test_velocity_setpoint_is_encoded_and_bounded(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        transport = self.FakeTransport(())
        with MissionLauncher(transport) as launcher:
            launcher.send_velocity_setpoint(.2, -.1, 0)
            with self.assertRaises(ValueError):
                launcher.send_velocity_setpoint(.51, 0)
        parser = mavlink.MAVLink(None)
        messages = []
        for byte in transport.sent[-1]:
            message = parser.parse_char(bytes((byte,)))
            if message is not None:
                messages.append(message)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].get_type(), 'SET_POSITION_TARGET_LOCAL_NED')
        self.assertEqual(messages[0].coordinate_frame, mavlink.MAV_FRAME_LOCAL_NED)
        self.assertEqual(messages[0].type_mask, 0x0DC7)
        self.assertAlmostEqual(messages[0].vx, .2)
        self.assertAlmostEqual(messages[0].vy, -.1)
        self.assertAlmostEqual(messages[0].vz, 0)

    def test_reported_offboard_comes_from_px4_heartbeat(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        heartbeat = mavlink.MAVLink_heartbeat_message(
            mavlink.MAV_TYPE_QUADROTOR, mavlink.MAV_AUTOPILOT_PX4,
            mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 6 << 16,
            mavlink.MAV_STATE_ACTIVE, 3)
        transport = self.FakeTransport((heartbeat.pack(encoder),))
        with MissionLauncher(transport) as launcher:
            self.assertEqual(launcher.wait_reported_offboard(), 'offboard_reported')

    def test_rejection_timeout_and_close_are_bounded(self):
        from aerotrace.sitl_control import MissionLauncher
        transport = self.FakeTransport((self.ack(176, 2),))
        launcher = MissionLauncher(transport)
        with self.assertRaisesRegex(RuntimeError, 'rejected'):
            launcher.enter_offboard()
        launcher.close()
        launcher.close()
        self.assertTrue(transport.closed)

    def test_simulation_arm_requires_explicit_opt_in_and_matching_ack(self):
        from aerotrace.sitl_control import MissionLauncher
        transport = self.FakeTransport((self.ack(400, 0),))
        launcher = MissionLauncher(transport)
        with self.assertRaisesRegex(PermissionError, 'simulation_opt_in=True'):
            launcher.arm_simulation()
        self.assertEqual(transport.sent, [])
        with self.assertRaisesRegex(RuntimeError, 'sender is not running'):
            launcher.arm_simulation(simulation_opt_in=True)
        self.assertEqual(transport.sent, [])
        launcher.start_gcs_heartbeat()
        self.assertEqual(launcher.arm_simulation(simulation_opt_in=True), 'arm_accepted')
        launcher.close()

    def test_arm_denial_surfaces_px4_ack_reason_without_force_arm(self):
        from aerotrace.sitl_control import MissionLauncher
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        denial = mavlink.MAVLink_command_ack_message(
            mavlink.MAV_CMD_COMPONENT_ARM_DISARM, mavlink.MAV_RESULT_DENIED)
        status = mavlink.MAVLink_statustext_message(mavlink.MAV_SEVERITY_ERROR,
                                                     b'Preflight Fail: local position invalid')
        transport = self.FakeTransport((status.pack(encoder), denial.pack(encoder)))
        with MissionLauncher(transport) as launcher:
            launcher.start_gcs_heartbeat(interval_s=5)
            with self.assertRaisesRegex(RuntimeError, 'Preflight Fail: local position invalid'):
                launcher.arm_simulation(simulation_opt_in=True)
            self.assertEqual(len(transport.sent), 2)

    def test_injected_non_loopback_transport_is_rejected(self):
        from aerotrace.sitl_control import MissionLauncher
        transport = self.FakeTransport()
        transport.getpeername = lambda: ('192.0.2.10', 14580)
        with self.assertRaisesRegex(ValueError, 'loopback endpoints'):
            MissionLauncher(transport)
        self.assertEqual(transport.sent, [])
        transport = self.FakeTransport()
        with MissionLauncher(transport, ack_timeout=.01) as launcher:
            with self.assertRaises(TimeoutError):
                launcher.enter_offboard()
        self.assertLessEqual(transport.timeout, .01)
        self.assertTrue(transport.closed)


class SITLMissionRunnerTests(unittest.TestCase):
    class Launcher:
        def __init__(self, fail=False):
            self.sent = []
            self.closed = False
            self.fail = fail

        def send_velocity_setpoint(self, *value):
            if self.fail:
                raise OSError('dropped send')
            self.sent.append(value)

        def close(self):
            self.closed = True

    class Controller:
        class Command:
            forward_m_s, right_m_s, status = .2, -.1, 'tracking'

        def update(self, _frame, *, now_ns):
            return self.Command()

    @staticmethod
    def setup_runner(fail=False):
        from aerotrace.frame_transform import FrameTransform
        from aerotrace.sitl_control import SITLMissionRunner
        from aerotrace.gazebo_camera import CameraFrame
        transform = FrameTransform('body_frd', 'local_ned', 'body', 'px4',
                                   ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0))
        frame = CameraFrame('/cam', 1, 1, 1, 'mono8', b'\0', 100,
                            'gazebo_clock', '2027-01-01T00:00:00Z', 'synthetic_fixture', 'f-7')
        launcher = SITLMissionRunnerTests.Launcher(fail)
        runner = SITLMissionRunner(launcher, SITLMissionRunnerTests.Controller(),
                                   clock_mapper=lambda _clock, stamp: stamp,
                                   velocity_transform=transform, period_s=.02)
        return runner, launcher, frame

    def test_frame_id_and_clocks_are_retained_for_policy_decision(self):
        runner, _, frame = self.setup_runner()
        runner.start()
        try:
            decision = runner.update(frame, now_source_ns=120, now_clock='gazebo_clock')
            self.assertEqual(decision['input_frame_id'], 'f-7')
            self.assertEqual(decision['source_time_ns'], 100)
            self.assertEqual(decision['reference_frame'], 'local_ned')
        finally:
            runner.close()

    def test_visual_update_uses_fresh_attitude_transform_and_records_it(self):
        from aerotrace.frame_transform import FrameTransform
        runner, _, frame = self.setup_runner()
        # 90 degree yaw: body forward becomes local east/right.
        transform = FrameTransform('body_frd', 'local_ned', 'body', 'ned',
            ((0, -1, 0), (1, 0, 0), (0, 0, 1)), (0, 0, 0))
        runner.start()
        try:
            decision = runner.update(frame, now_source_ns=120, now_clock='gazebo_clock',
                velocity_transform=transform, attitude_received_monotonic_s=1.25)
            self.assertEqual(decision['velocity_m_s'], [0.1, 0.2, 0.0])
            self.assertEqual(decision['attitude_received_monotonic_s'], 1.25)
            self.assertEqual(decision['transform_rotation'], [list(r) for r in transform.rotation])
        finally:
            runner.close()

    def test_stale_or_unmapped_input_stops_and_fails_closed(self):
        runner, _, frame = self.setup_runner()
        runner.start()
        try:
            with self.assertRaisesRegex(RuntimeError, 'stale'):
                runner.update(frame, now_source_ns=300_000_200, now_clock='gazebo_clock')
        finally:
            runner.close()
        runner, _, frame = self.setup_runner()
        runner.start()
        try:
            runner.clock_mapper = lambda *_: None
            with self.assertRaisesRegex(RuntimeError, 'clock mapping'):
                runner.update(frame, now_source_ns=120, now_clock='gazebo_clock')
        finally:
            runner.close()

    def test_dropped_send_is_reported_and_cleanup_closes_transport(self):
        runner, launcher, _ = self.setup_runner(fail=True)
        runner.start()
        import time
        time.sleep(.04)
        with self.assertRaisesRegex(RuntimeError, 'transmission failed'):
            runner.update(self.setup_runner()[2], now_source_ns=120,
                          now_clock='gazebo_clock')
        with self.assertRaisesRegex(RuntimeError, 'setpoint sender failed') as raised:
            runner.close()
        self.assertIsInstance(raised.exception.__cause__, OSError)
        self.assertIn('dropped send', str(raised.exception.__cause__))
        self.assertTrue(launcher.closed)

    def test_stop_setpoints_keeps_launcher_alive_for_autonomous_landing(self):
        runner, launcher, _ = self.setup_runner()
        runner.start()
        runner.stop_setpoints()
        self.assertFalse(launcher.closed)
        runner.close()
        self.assertTrue(launcher.closed)


if __name__ == '__main__':
    unittest.main()
