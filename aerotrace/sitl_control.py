"""Fixed local UDP boundary for the first pinned PX4 SITL offboard instance.

This transport does not encode MAVLink or establish that its peer is PX4 SITL.
"""

import socket
import threading
import time
from collections import deque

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
        self._heartbeat_stop = threading.Event()
        self._heartbeat_thread = None
        self._heartbeat_error = None
        self._heartbeat_last_send = None
        self._heartbeat_interval_s = None
        self._send_lock = threading.Lock()
        self._receive_lock = threading.Lock()
        self.last_status_text = []
        from pymavlink.dialects.v20 import common as mavlink
        self._rx_parser = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        self._rx_parser.robust_parsing = True
        self._rx_acks = deque()
        self._rx_state = {}
        self._latest_landed_state = None
        self.discarded_packets = 0
        self.discarded_by_type = {}

    def _send(self, payload):
        # Heartbeat and mission sends share one serialized transport writer.
        with self._send_lock:
            if self._closed:
                raise RuntimeError('launcher is closed')
            return self._transport.send(payload)

    def _dispatch(self, packet):
        kind = packet.get_type()
        if kind == 'COMMAND_ACK':
            # ACKs carry command identity; never overwrite or silently evict one.
            if len(self._rx_acks) >= 64:
                raise RuntimeError('MAVLink COMMAND_ACK backlog exceeded 64; refusing to lose acknowledgments')
            self._rx_acks.append(packet)
        elif kind in ('HEARTBEAT', 'STATUSTEXT', 'LOCAL_POSITION_NED', 'ESTIMATOR_STATUS', 'EXTENDED_SYS_STATE'):
            header = packet.get_header()
            key = (header.srcSystem, header.srcComponent, kind)
            if kind == 'EXTENDED_SYS_STATE':
                if key[0:2] == (1, 1):
                    self._latest_landed_state = (key, packet, self._clock())
            else:
                self._rx_state[key] = packet
        else:
            self.discarded_packets += 1
            self.discarded_by_type[kind] = self.discarded_by_type.get(kind, 0) + 1

    def _next_packet(self, deadline, predicate):
        # Serialize every receive/parser operation, even if callers overlap.
        with self._receive_lock:
            return self._read_next_packet(deadline, predicate)

    def _read_next_packet(self, deadline, predicate):
        """Return a matching ACK or latest state sample; discard other traffic explicitly."""
        while True:
            for index, packet in enumerate(self._rx_acks):
                if predicate(packet):
                    del self._rx_acks[index]
                    return packet
            for key, packet in tuple(self._rx_state.items()):
                if predicate(packet):
                    del self._rx_state[key]
                    return packet
            remaining = deadline - self._clock()
            if remaining <= 0:
                return None
            self._transport.settimeout(remaining)
            try:
                chunk = self._transport.recv(4096)
            except socket.timeout:
                return None
            for byte in chunk:
                packet = self._rx_parser.parse_char(bytes((byte,)))
                if packet is not None:
                    self._dispatch(packet)

    @staticmethod
    def _is_px4(packet):
        return (packet.get_header().srcSystem == 1
                and packet.get_header().srcComponent == 1)

    def _request_message_interval(self, mavlink, message_id, deadline):
        command = mavlink.MAV_CMD_SET_MESSAGE_INTERVAL
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        request = mavlink.MAVLink_command_long_message(
            1, 1, command, 0, message_id, 50_000, 0, 0, 0, 0, 0)
        self._send(request.pack(encoder))
        while True:
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and item.get_type() in ('STATUSTEXT', 'COMMAND_ACK')
                and (item.get_type() == 'STATUSTEXT' or item.command == command)))
            if packet is None:
                raise TimeoutError(f'timed out requesting PX4 message {message_id} interval; '
                                   f'latest PX4 status: {self.last_status_text[-1] if self.last_status_text else "none"}')
            if self._is_px4(packet) and packet.get_type() == 'STATUSTEXT':
                self.last_status_text.append(str(packet.text).rstrip('\x00'))
                self.last_status_text = self.last_status_text[-20:]
            if (self._is_px4(packet) and packet.get_type() == 'COMMAND_ACK'
                    and packet.command == command):
                if packet.result != mavlink.MAV_RESULT_ACCEPTED:
                    reason = getattr(packet, 'result_param2', 0)
                    status = self.last_status_text[-1] if self.last_status_text else 'no STATUSTEXT received'
                    raise RuntimeError(f'PX4 rejected message interval request for {message_id}: '
                                       f'result {packet.result}, extended result {reason}; {status}')
                return

    def request_landed_state(self, timeout=2.0):
        """Request PX4 EXTENDED_SYS_STATE at 20 Hz and require its command ACK."""
        if type(timeout) not in (int, float) or not 0 < timeout <= 10:
            raise ValueError('landed-state interval timeout must be in (0, 10] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        self._request_message_interval(mavlink, mavlink.MAVLINK_MSG_ID_EXTENDED_SYS_STATE,
                                       self._clock() + timeout)

    def poll_landed_state(self, *, stale_after_s=0.5, timeout_s=0.01):
        """Return fresh PX4 landed state and receive time, or None when unavailable."""
        if not 0 < stale_after_s <= 10 or not 0 <= timeout_s <= 1:
            raise ValueError('invalid landed-state freshness or poll bound')
        deadline = self._clock() + timeout_s
        self._next_packet(deadline, lambda item: self._is_px4(item) and
                          item.get_type() == 'EXTENDED_SYS_STATE')
        if self._latest_landed_state is None:
            return None
        key, packet, received = self._latest_landed_state
        if key[0:2] != (1, 1):
            return None
        age = self._clock() - received
        if age < 0 or age > stale_after_s:
            return None
        return {'landed_state': int(packet.landed_state), 'received_monotonic_s': received,
                'age_s': age}

    def start_gcs_heartbeat(self, interval_s=1.0, startup_timeout_s=2.0):
        """Start periodic GCS heartbeats after a bounded successful initial send."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        if self._heartbeat_thread is not None:
            return
        if type(interval_s) not in (int, float) or not 0.2 <= interval_s <= 5:
            raise ValueError('heartbeat interval must be in [0.2, 5] seconds')
        if type(startup_timeout_s) not in (int, float) or not 0 < startup_timeout_s <= 10:
            raise ValueError('heartbeat startup timeout must be in (0, 10] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        payload = mavlink.MAVLink_heartbeat_message(
            mavlink.MAV_TYPE_GCS, mavlink.MAV_AUTOPILOT_INVALID, 0, 0,
            mavlink.MAV_STATE_ACTIVE, 3).pack(encoder)
        deadline = time.monotonic() + startup_timeout_s
        while True:
            try:
                self._send(payload)
                self._heartbeat_last_send = self._clock()
                self._heartbeat_interval_s = float(interval_s)
                break
            except OSError as exc:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError('GCS heartbeat startup failed after bounded retries') from exc
                time.sleep(min(0.05, remaining))

        def run():
            while not self._heartbeat_stop.is_set():
                if self._heartbeat_stop.wait(interval_s):
                    return
                try:
                    self._send(payload)
                    self._heartbeat_last_send = self._clock()
                except (OSError, RuntimeError) as exc:
                    self._heartbeat_error = exc
                    self._heartbeat_stop.set()
                    return
        self._heartbeat_thread = threading.Thread(target=run, name='aerotrace-gcs-heartbeat', daemon=True)
        self._heartbeat_thread.start()

    def require_recent_gcs_heartbeat(self, max_age_s=3.0):
        """Fail closed when the periodic GCS sender is absent, failed or stale."""
        if type(max_age_s) not in (int, float) or not 0 < max_age_s <= 10:
            raise ValueError('GCS heartbeat freshness bound must be in (0, 10] seconds')
        if self._heartbeat_error is not None:
            raise RuntimeError(f'GCS heartbeat thread failed: {self._heartbeat_error}') from self._heartbeat_error
        if self._heartbeat_thread is None or self._heartbeat_stop.is_set():
            raise RuntimeError('GCS heartbeat sender is not running')
        age = self._clock() - self._heartbeat_last_send
        if age < 0 or age > max_age_s:
            raise RuntimeError(f'GCS heartbeat send is stale ({age:.3f}s old)')
        return {'status': 'recent_local_send', 'age_s': age,
                'interval_s': self._heartbeat_interval_s}

    def wait_prearm_readiness(self, position_m, timeout=15.0):
        """Require finite local position and PX4 estimator health flags before arm."""
        import math
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(timeout) not in (int, float) or not 0 < timeout <= 60:
            raise ValueError('readiness timeout must be in (0, 60] seconds')
        if (not isinstance(position_m, (tuple, list)) or len(position_m) != 3
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in position_m)):
            raise ValueError('prearm readiness requires finite LOCAL_POSITION_NED coordinates')
        from pymavlink.dialects.v20 import common as mavlink
        required = (mavlink.ESTIMATOR_ATTITUDE | mavlink.ESTIMATOR_VELOCITY_HORIZ |
                    mavlink.ESTIMATOR_VELOCITY_VERT | mavlink.ESTIMATOR_POS_VERT_ABS)
        horizontal_position = mavlink.ESTIMATOR_POS_HORIZ_REL | mavlink.ESTIMATOR_POS_HORIZ_ABS
        deadline = self._clock() + timeout
        message_ids = (mavlink.MAVLINK_MSG_ID_LOCAL_POSITION_NED,
                       mavlink.MAVLINK_MSG_ID_ESTIMATOR_STATUS)
        for message_id in message_ids:
            self._request_message_interval(mavlink, message_id, deadline)
        observed_flags = None
        local_position = None
        while True:
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and item.get_type() in ('STATUSTEXT', 'LOCAL_POSITION_NED', 'ESTIMATOR_STATUS')))
            if packet is None:
                missing = required & ~(observed_flags or 0)
                needs_horizontal = observed_flags is None or not observed_flags & horizontal_position
                raise TimeoutError(f'PX4 prearm readiness timed out; fresh LOCAL_POSITION_NED '
                    f'{"missing" if local_position is None else "observed"}; estimator flags missing '
                    f'0x{missing:x}; observed flags '
                    f'{"none" if observed_flags is None else f"0x{observed_flags:x}"}; '
                    f'horizontal position flag missing={needs_horizontal}; '
                    f'latest PX4 status: {self.last_status_text[-1] if self.last_status_text else "none"}')
            if packet.get_type() == 'STATUSTEXT':
                self.last_status_text.append(str(packet.text).rstrip('\x00'))
                self.last_status_text = self.last_status_text[-20:]
            elif packet.get_type() == 'LOCAL_POSITION_NED':
                values = (packet.x, packet.y, packet.z, packet.vx, packet.vy, packet.vz)
                if all(math.isfinite(value) for value in values):
                    local_position = {'position_m': [packet.x, packet.y, packet.z],
                                      'velocity_m_s': [packet.vx, packet.vy, packet.vz],
                                      'time_boot_ms': int(packet.time_boot_ms)}
            elif packet.get_type() == 'ESTIMATOR_STATUS':
                observed_flags = int(packet.flags)
            if (local_position is not None and observed_flags is not None
                    and observed_flags & required == required
                    and observed_flags & horizontal_position):
                return {**local_position, 'estimator_flags': observed_flags,
                        'required_flags': required, 'horizontal_position_flags': horizontal_position,
                        'source_system': 1, 'source_component': 1,
                        'status_text': self.last_status_text[-1] if self.last_status_text else None}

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
        return self._send(message.pack(encoder))

    def wait_reported_offboard(self, timeout=2.0):
        """Wait for PX4 HEARTBEAT custom mode to report main mode OFFBOARD."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(timeout) not in (int, float) or not 0 < timeout <= 10:
            raise ValueError('timeout must be in (0, 10] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        deadline = self._clock() + timeout
        while True:
            packet = self._next_packet(deadline, lambda item: (
                item.get_type() == 'HEARTBEAT' and self._is_px4(item)))
            if packet is None:
                raise TimeoutError('timed out waiting for PX4 reported Offboard mode')
            if packet.autopilot == mavlink.MAV_AUTOPILOT_PX4 and ((packet.custom_mode >> 16) & 0xff) == 6:
                return 'offboard_reported'

    def wait_valid_heartbeat(self, timeout=10.0):
        """Require a PX4 heartbeat from the pinned vehicle before priming setpoints."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(timeout) not in (int, float) or not 0 < timeout <= 60:
            raise ValueError('heartbeat timeout must be in (0, 60] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        deadline = self._clock() + timeout
        while True:
            packet = self._next_packet(deadline, lambda item: (
                item.get_type() == 'HEARTBEAT' and self._is_px4(item)))
            if packet is None:
                raise TimeoutError('timed out waiting for PX4 heartbeat from system 1 component 1')
            if packet.autopilot == mavlink.MAV_AUTOPILOT_PX4:
                return 'px4_heartbeat_valid'

    def enter_offboard(self):
        """Request PX4 Offboard and return only after its matching accepted ACK."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        from pymavlink.dialects.v20 import common as mavlink

        command = mavlink.MAV_CMD_DO_SET_MODE
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        # PX4 custom mode: main mode OFFBOARD (6), with custom mode enabled.
        msg = mavlink.MAVLink_command_long_message(
            1, 1, command, 0, mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            6, 0, 0, 0, 0, 0)
        self._send(msg.pack(encoder))
        deadline = self._clock() + self.ack_timeout
        while True:
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and (item.get_type() == 'STATUSTEXT'
                or (item.get_type() == 'COMMAND_ACK' and item.command == command))))
            if packet is None:
                raise TimeoutError('timed out waiting for PX4 set-mode acknowledgment')
            if packet.get_type() == 'STATUSTEXT':
                self.last_status_text.append(str(packet.text).rstrip('\x00'))
                self.last_status_text = self.last_status_text[-20:]
                continue
            if packet.result != mavlink.MAV_RESULT_ACCEPTED:
                raise RuntimeError(f'PX4 rejected set-mode command: result {packet.result}')
            return 'offboard_requested'

    def request_land(self):
        """Request PX4's autonomous Land mode and require its matching ACK."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        from pymavlink.dialects.v20 import common as mavlink
        command = mavlink.MAV_CMD_NAV_LAND
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        # PX4 Land mode lands at the position where this command is accepted.
        message = mavlink.MAVLink_command_long_message(
            1, 1, command, 0, 0, 0, 0, 0, 0, 0, 0)
        self._send(message.pack(encoder))
        deadline = self._clock() + self.ack_timeout
        while True:
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and (item.get_type() == 'STATUSTEXT'
                or (item.get_type() == 'COMMAND_ACK' and item.command == command))))
            if packet is None:
                raise TimeoutError('timed out waiting for PX4 NAV_LAND acknowledgment')
            if packet.get_type() == 'STATUSTEXT':
                self.last_status_text.append(str(packet.text).rstrip('\x00'))
                self.last_status_text = self.last_status_text[-20:]
                continue
            if packet.result != mavlink.MAV_RESULT_ACCEPTED:
                reason = getattr(packet, 'result_param2', 0)
                status = self.last_status_text[-1] if self.last_status_text else 'no STATUSTEXT received'
                raise RuntimeError(f'PX4 rejected NAV_LAND command: result {packet.result}, '
                                   f'extended result {reason}; {status}')
            return 'land_accepted'

    def poll_reported_land(self, timeout=0.01):
        """Independently observe PX4 AUTO_LAND in a fresh PX4 heartbeat."""
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(timeout) not in (int, float) or not 0 <= timeout <= 1:
            raise ValueError('land-mode observation poll must be in [0, 1] seconds')
        from pymavlink.dialects.v20 import common as mavlink
        deadline = self._clock() + timeout
        packet = self._next_packet(deadline, lambda item: (
            self._is_px4(item) and item.get_type() in ('HEARTBEAT', 'STATUSTEXT')))
        while packet is not None and packet.get_type() == 'STATUSTEXT':
            status = str(packet.text).rstrip('\x00')
            self.last_status_text.append(status)
            self.last_status_text = self.last_status_text[-20:]
            if 'failsafe' in status.lower():
                raise RuntimeError(f'PX4 failsafe during Land handoff: {status}')
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and item.get_type() in ('HEARTBEAT', 'STATUSTEXT')))
        if packet is None or packet.autopilot != mavlink.MAV_AUTOPILOT_PX4:
            return None
        custom_mode = int(packet.custom_mode)
        main_mode = (custom_mode >> 16) & 0xff
        sub_mode = (custom_mode >> 24) & 0xff
        # PX4 custom main mode AUTO (4), submode LAND (6).
        if main_mode == 4 and sub_mode == 6:
            return {'mode': 'auto_land', 'main_mode': main_mode,
                    'sub_mode': sub_mode, 'received_monotonic_s': self._clock()}
        return None

    def arm_simulation(self, *, simulation_opt_in=False, arm=True):
        """Arm/disarm the explicitly local SITL vehicle and require its ACK.

        This method is intentionally exposed only on the fixed loopback
        transport. Callers must obtain a separate operator opt-in before arm.
        """
        if self._closed:
            raise RuntimeError('launcher is closed')
        if type(simulation_opt_in) is not bool or not simulation_opt_in:
            raise PermissionError('arming requires explicit simulation_opt_in=True')
        if arm:
            self.require_recent_gcs_heartbeat()
        from pymavlink.dialects.v20 import common as mavlink
        command = mavlink.MAV_CMD_COMPONENT_ARM_DISARM
        encoder = mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
        message = mavlink.MAVLink_command_long_message(
            1, 1, command, 0, 1.0 if arm else 0.0, 0, 0, 0, 0, 0, 0)
        self._send(message.pack(encoder))
        deadline = self._clock() + self.ack_timeout
        while True:
            packet = self._next_packet(deadline, lambda item: (
                self._is_px4(item) and (item.get_type() == 'STATUSTEXT'
                or (item.get_type() == 'COMMAND_ACK' and item.command == command))))
            if packet is None:
                raise TimeoutError('timed out waiting for PX4 arm acknowledgment')
            if packet.get_type() == 'STATUSTEXT':
                self.last_status_text.append(str(packet.text).rstrip('\x00'))
                self.last_status_text = self.last_status_text[-20:]
                continue
            if packet.result != mavlink.MAV_RESULT_ACCEPTED:
                reason = getattr(packet, 'result_param2', 0)
                status = self.last_status_text[-1] if self.last_status_text else 'no STATUSTEXT received'
                raise RuntimeError(f'PX4 rejected {"arm" if arm else "disarm"} command: '
                                   f'result {packet.result}, extended result {reason}; {status}')
            return 'arm_accepted' if arm else 'disarm_accepted'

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
        self._heartbeat_stop.set()
        if self._heartbeat_thread is not None:
            self._heartbeat_thread.join(timeout=2)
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
        self._started_at = None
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


class SITLMissionRunner:
    """Bounded threaded setpoint stream with fail-closed frame provenance.

    The caller supplies a clock mapper ``(clock_name, source_ns) -> sim_ns``
    and a named FrameTransform from ``body_frd`` to ``local_ned``. Native
    camera timestamps and PX4 timestamps are never compared directly.
    """

    def __init__(self, launcher, controller, *, clock_mapper, velocity_transform,
                 period_s=0.05, stale_after_ns=250_000_000):
        import threading
        from aerotrace.frame_transform import FrameTransform
        if not callable(clock_mapper):
            raise ValueError('an explicit clock mapper is required')
        if (not isinstance(velocity_transform, FrameTransform)
                or velocity_transform.source_frame != 'body_frd'
                or velocity_transform.target_frame != 'local_ned'):
            raise ValueError('an explicit body_frd to local_ned transform is required')
        if type(period_s) not in (int, float) or not 0.02 <= period_s <= 0.2:
            raise ValueError('period_s must be between 0.02 and 0.2 seconds')
        if type(stale_after_ns) is not int or stale_after_ns <= 0:
            raise ValueError('stale_after_ns must be positive')
        self.launcher, self.controller = launcher, controller
        self.clock_mapper, self.velocity_transform = clock_mapper, velocity_transform
        self.period_s, self.stale_after_ns = float(period_s), stale_after_ns
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._target = (0.0, 0.0, 0.0)
        self._error = None
        self._sender_error = None
        self._last_input = None
        self._last_sim_ns = None
        self._last_send = None
        self.decisions = []
        self.sent_setpoints = []

    def start(self):
        import threading
        if self._thread is not None:
            raise RuntimeError('runner already started')
        self._thread = threading.Thread(target=self._send_loop, name='sitl-setpoints', daemon=True)
        self._started_at = time.monotonic()
        self._thread.start()
        return self

    def _send_loop(self):
        import time
        while not self._stop.is_set():
            with self._lock:
                target = self._target
                last_input = self._last_input
            if (last_input is not None and
                    time.monotonic() - last_input > self.stale_after_ns / 1_000_000_000):
                self._error = TimeoutError('camera or telemetry input became stale')
                self._stop.set()
                return
            try:
                self.launcher.send_velocity_setpoint(*target)
                self._last_send = time.monotonic()
                self.sent_setpoints.append({'timestamp_monotonic_s': self._last_send,
                                            'velocity_m_s': list(target),
                                            'reference_frame': 'local_ned',
                                            'input_frame_id': (self.decisions[-1]['input_frame_id']
                                                               if self.decisions else None)})
            except Exception as exc:
                self._error = exc
                self._sender_error = exc
                self._stop.set()
                return
            self._stop.wait(self.period_s)

    def update(self, frame, *, now_source_ns, now_clock, telemetry_fresh=True,
               velocity_transform=None, attitude_received_monotonic_s=None):
        """Apply one policy frame; return its ID and source-clock provenance."""
        import time
        if self._error is not None:
            raise RuntimeError('setpoint transmission failed') from self._error
        if self._thread is None or self._stop.is_set():
            raise RuntimeError('runner is not streaming')
        if type(telemetry_fresh) is not bool or not telemetry_fresh:
            self._fail_closed('telemetry is stale or unavailable')
            raise RuntimeError('telemetry is stale or unavailable')
        frame_id = getattr(frame, 'frame_id', None)
        source_clock = getattr(frame, 'source_clock', None)
        stamp = getattr(frame, 'source_time_ns', None)
        if not isinstance(frame_id, str) or not frame_id.strip():
            self._fail_closed('camera frame ID is unavailable')
            raise RuntimeError('camera frame ID is unavailable')
        if not isinstance(source_clock, str) or type(stamp) is not int:
            self._fail_closed('camera source clock metadata is unavailable')
            raise RuntimeError('camera source clock metadata is unavailable')
        try:
            capture_sim_ns = self.clock_mapper(source_clock, stamp)
            now_sim_ns = self.clock_mapper(now_clock, now_source_ns)
        except Exception as exc:
            self._fail_closed('camera clock mapping is unavailable')
            raise RuntimeError('camera clock mapping is unavailable') from exc
        if (type(capture_sim_ns) is not int or type(now_sim_ns) is not int
                or capture_sim_ns < 0 or now_sim_ns < capture_sim_ns
                or now_sim_ns - capture_sim_ns > self.stale_after_ns):
            self._fail_closed('camera frame is stale or clock mapping invalid')
            raise RuntimeError('camera frame is stale or clock mapping invalid')
        from dataclasses import replace
        policy_frame = replace(frame, source_time_ns=capture_sim_ns,
                               source_clock='mapped_simulation_clock')
        command = self.controller.update(policy_frame, now_ns=now_sim_ns)
        transform = velocity_transform or self.velocity_transform
        if (not isinstance(transform, type(self.velocity_transform))
                or transform.source_frame != 'body_frd' or transform.target_frame != 'local_ned'):
            self._fail_closed('fresh body-to-NED attitude transform is unavailable')
            raise RuntimeError('fresh body-to-NED attitude transform is unavailable')
        vector = (command.forward_m_s, command.right_m_s, 0.0)
        origin = transform.transform_point((0, 0, 0))
        endpoint = transform.transform_point(vector)
        target = tuple(endpoint[i] - origin[i] for i in range(3))
        if command.status != 'tracking':
            target = (0.0, 0.0, 0.0)
        with self._lock:
            self._target = target
        self._last_input = time.monotonic()
        self._last_sim_ns = now_sim_ns
        decision = {'input_frame_id': frame_id, 'source_clock': source_clock,
                    'source_time_ns': stamp, 'mapped_sim_time_ns': capture_sim_ns,
                    'velocity_m_s': list(target), 'status': command.status,
                    'reference_frame': 'local_ned',
                    'attitude_received_monotonic_s': attitude_received_monotonic_s,
                    'transform_rotation': [list(row) for row in transform.rotation]}
        self.decisions.append(decision)
        return decision

    def command_velocity(self, velocity_local_ned_m_s, *, phase, input_frame_id):
        """Set a bounded phase velocity while retaining a frame-linked action."""
        import math, time
        if not isinstance(phase, str) or not phase.strip():
            raise ValueError('mission phase is required')
        if not isinstance(input_frame_id, str) or not input_frame_id.strip():
            raise ValueError('input frame ID is required')
        if (not isinstance(velocity_local_ned_m_s, (tuple, list))
                or len(velocity_local_ned_m_s) != 3
                or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > .5
                       for v in velocity_local_ned_m_s)):
            raise ValueError('local NED velocity must have three finite values within 0.5 m/s')
        if self._thread is None or self._stop.is_set():
            raise RuntimeError('runner is not streaming')
        with self._lock:
            self._target = tuple(float(v) for v in velocity_local_ned_m_s)
        self._last_input = time.monotonic()
        decision = {'input_frame_id': input_frame_id, 'phase': phase,
                    'velocity_m_s': list(self._target), 'reference_frame': 'local_ned'}
        self.decisions.append(decision)
        return decision

    def activate(self):
        """Keep the independent stream running through ACK and mode checks."""
        import time
        if self._thread is None:
            raise RuntimeError('runner is not streaming')
        deadline = time.monotonic() + 3.0
        while time.monotonic() - self._started_at < 1.1:
            if self._error is not None or self._stop.is_set():
                raise RuntimeError('setpoint stream failed before mode request') from self._error
            if time.monotonic() >= deadline:
                self._fail_closed('setpoint priming deadline expired')
                raise TimeoutError('setpoint priming deadline expired')
            time.sleep(min(self.period_s, 0.02))
        result = self.launcher.enter_offboard()
        if result != 'offboard_requested':
            raise RuntimeError('mode command was not accepted')
        mode = self.launcher.wait_reported_offboard()
        if mode != 'offboard_reported':
            raise RuntimeError('PX4 did not independently report Offboard')
        return mode

    def _zero(self):
        with self._lock:
            self._target = (0.0, 0.0, 0.0)

    def _fail_closed(self, reason):
        self._zero()
        if self._error is None:
            self._error = RuntimeError(reason)
        self._stop.set()

    def close(self):
        try:
            self.stop_setpoints()
        finally:
            self.launcher.close()

    def stop_setpoints(self):
        """Stop the offboard sender without closing the GCS heartbeat transport."""
        self._stop.set()
        sender_error = self._sender_error
        if self._thread is not None:
            self._thread.join(timeout=max(1.0, self.period_s * 4))
            if self._thread.is_alive():
                raise TimeoutError('setpoint sender did not stop')
            self._thread = None
        sender_error = self._sender_error or sender_error
        self._zero()
        if sender_error is not None:
            raise RuntimeError('setpoint sender failed') from sender_error

    def __enter__(self):
        return self.start()

    def __exit__(self, *_exc):
        self.close()
