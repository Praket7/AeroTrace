"""Fixed local UDP boundary for the first pinned PX4 SITL offboard instance.

This transport does not encode MAVLink or establish that its peer is PX4 SITL.
"""

import socket

LOCAL_ENDPOINT = ('127.0.0.1', 14540)
SITL_ENDPOINT = ('127.0.0.1', 14580)


def open_control_transport(endpoint=SITL_ENDPOINT):
    """Open the fixed loopback transport; reject all other destinations first.

    The caller owns the returned connected UDP socket. A failed bind or connect
    closes it and propagates the error; there is no fallback to another address.
    """
    if (type(endpoint) is not tuple or len(endpoint) != 2
            or type(endpoint[0]) is not str or type(endpoint[1]) is not int
            or endpoint != SITL_ENDPOINT):
        raise ValueError('only the configured local SITL endpoint is supported')
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(LOCAL_ENDPOINT)
        sock.connect(SITL_ENDPOINT)
    except BaseException:
        sock.close()
        raise
    return sock
