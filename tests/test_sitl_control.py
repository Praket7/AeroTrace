import unittest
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


if __name__ == '__main__':
    unittest.main()
