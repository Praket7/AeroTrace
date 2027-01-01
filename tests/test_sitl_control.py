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


if __name__ == '__main__':
    unittest.main()
