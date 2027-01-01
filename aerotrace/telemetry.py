"""Map decoded MAVLink LOCAL_POSITION_NED samples without aligning clocks."""
from dataclasses import dataclass
from datetime import datetime, timezone
import importlib
import math
import socket
import time


@dataclass(frozen=True)
class LocalPosition:
    source_system: int
    source_component: int
    source_time_ms: int
    source_clock: str
    arrival_utc: str
    provenance: str
    frame: str
    position_m: tuple[float, float, float]
    velocity_m_s: tuple[float, float, float]


@dataclass(frozen=True)
class TelemetryResult:
    status: str
    sample: LocalPosition | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ReceiverStats:
    datagrams: int
    valid_packets: int
    mapped_messages: int
    malformed_packets: int
    sequence_gaps: int
    sequence_duplicates: int
    sequence_out_of_order: int
    foreign_sources: int


class MavlinkTelemetryReceiver:
    """Loopback-only MAVLink v2 UDP receiver for explicit dialects."""

    MAX_DATAGRAM_BYTES = 280

    def __init__(self, port=14555, *, dialect='common', bind_host='127.0.0.1',
                 source_system=None, source_component=None):
        if bind_host != '127.0.0.1':
            raise ValueError('receiver binds only to IPv4 loopback 127.0.0.1')
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError('port must be an integer from 0 through 65535')
        if not isinstance(dialect, str) or not dialect.isidentifier():
            raise ValueError('dialect must be an explicit pymavlink dialect name')
        for value, name in ((source_system, 'source_system'), (source_component, 'source_component')):
            if value is not None and (type(value) is not int or not 1 <= value <= 255):
                raise ValueError(name + ' must be an integer from 1 through 255')
        try:
            module = importlib.import_module('pymavlink.dialects.v20.' + dialect)
            mavlink_type = module.MAVLink
        except (ImportError, AttributeError) as exc:
            raise ValueError('unavailable MAVLink v2 dialect: ' + dialect) from exc
        self.dialect = dialect
        self.source_system = source_system
        self.source_component = source_component
        self._parser = mavlink_type(None)
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.bind(('127.0.0.1', port))
        self._socket.settimeout(0.25)
        self._last_sequence = {}
        self.latest_attitude = None
        self._counts = dict(datagrams=0, valid_packets=0, mapped_messages=0,
                            malformed_packets=0, sequence_gaps=0, sequence_duplicates=0,
                            sequence_out_of_order=0, foreign_sources=0)

    @property
    def address(self):
        return self._socket.getsockname()

    @property
    def stats(self):
        return ReceiverStats(**self._counts)

    def close(self):
        self._socket.close()

    def recv(self, timeout=None):
        """Return next mapped LOCAL_POSITION_NED, or None on timeout/non-target packets."""
        if timeout is not None and (type(timeout) not in (int, float) or timeout < 0):
            raise ValueError('timeout must be a nonnegative number or None')
        deadline = None if timeout is None else time.monotonic() + timeout
        first_poll = True
        while True:
            wait = 0.25 if deadline is None else max(0.0, min(0.25, deadline - time.monotonic()))
            if deadline is not None and wait <= 0 and not first_poll:
                return None
            self._socket.settimeout(wait)
            first_poll = False
            try:
                packet, address = self._socket.recvfrom(self.MAX_DATAGRAM_BYTES + 1)
            except (socket.timeout, BlockingIOError):
                if deadline is not None and time.monotonic() >= deadline:
                    return None
                continue
            self._counts['datagrams'] += 1
            if (address[0] != '127.0.0.1' or len(packet) > self.MAX_DATAGRAM_BYTES or
                    not packet or packet[0] != 0xfd):
                self._counts['malformed_packets'] += 1
                continue
            messages = []
            try:
                for byte in packet:
                    message = self._parser.parse_char(bytes((byte,)))
                    if message is not None:
                        messages.append(message)
            except Exception:
                self._counts['malformed_packets'] += 1
                continue
            if not messages:
                self._counts['malformed_packets'] += 1
                continue
            for message in messages:
                self._counts['valid_packets'] += 1
                header = message.get_header()
                system, component, seq = header.srcSystem, header.srcComponent, header.seq
                if ((self.source_system is not None and system != self.source_system) or
                        (self.source_component is not None and component != self.source_component)):
                    self._counts['foreign_sources'] += 1
                    continue
                stream = (system, component)
                previous = self._last_sequence.get(stream)
                if previous is not None:
                    delta = (seq - previous) & 0xff
                    if delta == 0:
                        self._counts['sequence_duplicates'] += 1
                        continue
                    if delta < 128:
                        self._counts['sequence_gaps'] += delta - 1
                    else:
                        self._counts['sequence_out_of_order'] += 1
                        continue
                self._last_sequence[stream] = seq
                if message.get_type() != 'LOCAL_POSITION_NED':
                    if message.get_type() == 'ATTITUDE_QUATERNION':
                        values = tuple(getattr(message, key, None) for key in ('q1', 'q2', 'q3', 'q4'))
                        if all(type(v) in (int, float) and math.isfinite(v) for v in values):
                            norm = math.sqrt(sum(v * v for v in values))
                            if abs(norm - 1.0) <= 0.02:
                                self.latest_attitude = {
                                    'quaternion_wxyz': tuple(v / norm for v in values),
                                    'received_monotonic_s': time.monotonic(),
                                    'time_boot_ms': int(getattr(message, 'time_boot_ms', 0)),
                                    'source_system': system, 'source_component': component}
                    continue
                mapped = map_local_position(message.to_dict(), source_system=system,
                                            source_component=component,
                                            arrival_utc=datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
                                            provenance='mavlink_transport')
                if mapped.status == 'available':
                    self._counts['mapped_messages'] += 1
                    return mapped
                self._counts['malformed_packets'] += 1


def map_local_position(message, *, source_system, source_component, arrival_utc, provenance):
    """Map a decoded message dictionary; None denotes a missing message.

    Source identifiers must come from the MAVLink packet, not its payload.
    """
    if message is None:
        return TelemetryResult('unavailable', reason='missing message')
    try:
        if not isinstance(message, dict) or message.get('mavpackettype') != 'LOCAL_POSITION_NED':
            raise ValueError('unsupported message type')
        if provenance not in ('synthetic_fixture', 'mavlink_transport'):
            raise ValueError('invalid provenance')
        if any(type(v) is not int or not 1 <= v <= 255 for v in (source_system, source_component)):
            raise ValueError('invalid source identity')
        if not isinstance(arrival_utc, str) or not arrival_utc.endswith('Z'):
            raise ValueError('invalid arrival timestamp')
        parsed = datetime.fromisoformat(arrival_utc[:-1] + '+00:00')
        if (parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0):
            raise ValueError('invalid arrival timestamp')
        stamp = message.get('time_boot_ms')
        if type(stamp) is not int or not 0 <= stamp <= 0xffffffff:
            raise ValueError('invalid boot timestamp')
        values = []
        for key in ('x', 'y', 'z', 'vx', 'vy', 'vz'):
            value = message.get(key)
            if type(value) not in (int, float):
                raise ValueError('missing or invalid ' + key)
            try:
                value = float(value)
            except OverflowError:
                raise ValueError('invalid ' + key) from None
            if not math.isfinite(value):
                raise ValueError('nonfinite ' + key)
            values.append(value)
        return TelemetryResult('available', LocalPosition(
            source_system, source_component, stamp, 'mavlink_time_boot_ms_unaligned',
            arrival_utc, provenance, 'px4_local_ned', tuple(values[:3]), tuple(values[3:])))
    except (ValueError, OverflowError) as exc:
        return TelemetryResult('unavailable', reason=str(exc))
