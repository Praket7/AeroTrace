"""Fixed local UDP boundary for the first pinned PX4 SITL offboard instance.

This transport does not encode MAVLink or establish that its peer is PX4 SITL.
"""

import socket
import time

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


class MissionLauncher:
    """Bounded PX4 Offboard mode request over the fixed local UDP transport.

    This control boundary never arms or takes off. The caller must stream
    bounded velocity setpoints before and during use.
    """

    def __init__(self, transport=None, *, ack_timeout=2.0, clock=time.monotonic):
        if type(ack_timeout) not in (int, float) or not 0 < ack_timeout <= 10:
            raise ValueError('ack_timeout must be in (0, 10] seconds')
        if transport is None:
            transport = open_control_transport()
        else:
            try:
                local = transport.getsockname()
                peer = transport.getpeername()
            except (AttributeError, OSError) as exc:
                raise ValueError('injected transport must be a connected loopback UDP socket') from exc
            if (local[0] != '127.0.0.1' or local[1] != LOCAL_ENDPOINT[1]
                    or peer[0] != '127.0.0.1' or peer[1] != SITL_ENDPOINT[1]):
                raise ValueError('transport must use the configured loopback endpoints')
        self._transport = transport
        self._clock = clock
        self.ack_timeout = float(ack_timeout)
        self._closed = False
        self._machine = None

    def send_velocity_setpoint(self, forward_m_s, right_m_s, down_m_s=0.0):
        """Transmit one local-NED velocity setpoint to the pinned SITL peer."""
        import math
        if self._closed:
            raise RuntimeError('launcher is closed')
        values = (forward_m_s, right_m_s, down_m_s)
        if any(type(value) not in (int, float) or not math.isfinite(value)
               or abs(value) > 0.5 for value in values):
            raise ValueError('velocity setpoints must be finite and within 0.5 m/s')
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        # Ignore position, acceleration, yaw and yaw rate; velocity is active.
        message = mavlink.MAVLink_set_position_target_local_ned_message(
            int(self._clock() * 1_000) & 0xffffffff,
            1, 1, mavlink.MAV_FRAME_LOCAL_NED, 0x0DC7,
            0.0, 0.0, 0.0, float(forward_m_s), float(right_m_s), float(down_m_s),
            0.0, 0.0, 0.0, 0.0, 0.0)
        return self._transport.send(message.pack(encoder))

    def wait_reported_offboard(self, timeout=2.0):
        """Wait for PX4 HEARTBEAT custom mode to report main mode OFFBOARD."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(timeout) not in (int, float) or not 0 < timeout <= 10:
            raise ValueError('timeout must be in (0, 10] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        parser = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        parser.robust_parsing = True
        deadline = self._clock() + timeout
        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise TimeoutError('timed out waiting for PX4 reported Offboard mode')
            self._transport.settimeout(remaining)
            try:
                chunk = self._transport.recv(4096)
            except socket.timeout as exc:
                raise TimeoutError('timed out waiting for PX4 reported Offboard mode') from exc
            for byte in chunk:
                packet = parser.parse_char(bytes((byte,)))
                if packet is None or packet.get_type() != 'HEARTBEAT':
                    continue
                if packet.get_header().srcSystem != 1:
                    continue
                if ((packet.custom_mode >> 16) & 0xff) == 6:
                    return 'offboard_reported'

    def enter_offboard(self):
        """Request PX4 Offboard and return only after its matching accepted ACK."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        from pymavlink.dialects.v20 import common as mavlink

        parser = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        parser.robust_parsing = True
        command = mavlink.MAV_CMD_DO_SET_MODE
        # PX4 custom mode: main mode OFFBOARD (6), with custom mode enabled.
        msg = mavlink.MAVLink_command_long_message(
            1, 1, command, 0, mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            6, 0, 0, 0, 0, 0)
        self._transport.send(msg.pack(parser))
        deadline = self._clock() + self.ack_timeout
        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise TimeoutError('timed out waiting for PX4 set-mode acknowledgment')
            self._transport.settimeout(remaining)
            try:
                chunk = self._transport.recv(4096)
            except socket.timeout as exc:
                raise TimeoutError('timed out waiting for PX4 set-mode acknowledgment') from exc
            for byte in chunk:
                packet = parser.parse_char(bytes((byte,)))
                if packet is None or packet.get_type() != 'COMMAND_ACK':
                    continue
                if packet.command != command:
                    continue
                if packet.result != mavlink.MAV_RESULT_ACCEPTED:
                    raise RuntimeError(f'PX4 rejected set-mode command: result {packet.result}')
                return 'offboard_requested'

    def transition(self, event):
        """Apply a mission event to the existing state machine."""
        from aerotrace.mission_state import MissionStateMachine
        if self._machine is None:
            self._machine = MissionStateMachine()
        return self._machine.transition(event)

    @property
    def state(self):
        return None if self._machine is None else self._machine.state

    def close(self):
        if not self._closed:
            self._closed = True
            self._transport.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()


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
