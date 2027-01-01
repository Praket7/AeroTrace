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


class SetpointLifecycle:
    """Caller-driven synthetic offboard lifecycle; emits no network traffic.

    Times are monotonic seconds. The caller reports only successful setpoint
    sends, matched command acknowledgments, and fresh flight-mode observations.
    A terminal failure requires a new instance before another attempt.
    """

    def __init__(self):
        self.state = 'priming'
        self.events = []
        self._last_time = None
        self._first_send = None
        self._last_send = None
        self._deadline = None
        self._accepted = False
        self._offboard = False

    def _time(self, now):
        import math
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError('time must be finite monotonic seconds')
        if self._last_time is not None and now < self._last_time:
            raise ValueError('time must not move backwards')
        self._last_time = now

    def _fail(self, now, reason):
        self.state = 'failed'
        self.events.append((now, reason))

    def tick(self, now):
        """Detect a missed stream or command deadline; call independently."""
        self._time(now)
        if self.state in ('failed', 'stopped'):
            return
        if self._last_send is not None and now - self._last_send >= 0.5:
            self._fail(now, 'setpoint_gap')
        elif self._deadline is not None and now >= self._deadline:
            self._fail(now, 'mode_timeout')

    def sent_setpoint(self, now):
        """Record an already successful send; no payload is sent here."""
        self.tick(now)
        if self.state in ('failed', 'stopped'):
            return
        if self._first_send is None:
            self._first_send = now
        self._last_send = now

    def request_offboard(self, now):
        """Authorize one external mode request after continuous priming."""
        self.tick(now)
        if (self.state != 'priming' or self._first_send is None
                or now - self._first_send <= 1.0):
            return False
        self.state = 'awaiting_mode'
        self._deadline = now + 2.0
        self.events.append((now, 'mode_requested'))
        return True

    def acknowledge(self, now, command, result):
        """Consume a matched mode-command result; unrelated ACKs are ignored."""
        self.tick(now)
        if self.state != 'awaiting_mode' or command != 'set_mode':
            return
        if result == 'in_progress':
            return
        if result != 'accepted':
            self._fail(now, 'mode_rejected')
            return
        self._accepted = True
        self._activate(now)

    def observe_mode(self, now, offboard):
        self.tick(now)
        if type(offboard) is not bool:
            raise ValueError('offboard must be boolean')
        if self.state == 'active' and not offboard:
            self._fail(now, 'offboard_lost')
        elif self.state == 'awaiting_mode':
            self._offboard = offboard
            self._activate(now)

    def _activate(self, now):
        if self._accepted and self._offboard:
            self.state = 'active'
            self._deadline = None
            self.events.append((now, 'offboard_active'))

    def stop(self, now):
        self.tick(now)
        if self.state != 'failed':
            self.state = 'stopped'
            self.events.append((now, 'stopped'))
