"""Map decoded MAVLink LOCAL_POSITION_NED samples without aligning clocks."""
from dataclasses import dataclass
from datetime import datetime
import math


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
