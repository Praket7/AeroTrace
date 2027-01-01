"""Bounded, one-sample Gazebo camera input; no simulator clock mapping assumed."""
import base64
import binascii
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone

from aerotrace.schema import ValidationError

_FORMATS = {'L_INT8': ('mono8', 1), 'RGB_INT8': ('rgb8', 3), 'BGR_INT8': ('bgr8', 3)}
_MAX_BYTES = 64 * 1024 * 1024

@dataclass(frozen=True)
class CameraFrame:
    topic: str
    width_px: int
    height_px: int
    step_bytes: int
    encoding: str
    data: bytes
    source_time_ns: int
    source_clock: str
    arrival_utc: str
    provenance: str

@dataclass(frozen=True)
class CameraResult:
    status: str
    frame: CameraFrame | None = None
    reason: str | None = None


def parse_image(message, *, topic, arrival_utc, provenance):
    """Validate the supported protobuf JSON image subset and preserve row padding."""
    if not isinstance(message, dict) or not isinstance(topic, str) or not topic.startswith('/'):
        raise ValidationError('expected image object and absolute topic')
    if provenance not in ('synthetic_fixture', 'gazebo_transport'):
        raise ValidationError('invalid provenance')
    try:
        parsed = datetime.fromisoformat(arrival_utc.replace('Z', '+00:00'))
        if not arrival_utc.endswith('Z') or (parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0):
            raise ValueError
    except (AttributeError, ValueError, TypeError):
        raise ValidationError('invalid UTC arrival timestamp') from None
    width, height, step = (message.get(k) for k in ('width', 'height', 'step'))
    if any(type(v) is not int or not 0 < v <= 2**32 - 1 for v in (width, height, step)):
        raise ValidationError('invalid image dimensions or step')
    fmt = message.get('pixel_format_type')
    if not isinstance(fmt, str) or fmt not in _FORMATS:
        raise ValidationError('unsupported pixel format')
    encoding, channels = _FORMATS[fmt]
    if step < width * channels or step * height > _MAX_BYTES:
        raise ValidationError('invalid or oversized image buffer')
    data = message.get('data')
    if not isinstance(data, str) or len(data) > 4 * ((_MAX_BYTES + 2) // 3):
        raise ValidationError('invalid image data')
    try:
        raw = base64.b64decode(data, validate=True)
    except (ValueError, binascii.Error):
        raise ValidationError('invalid base64 image data') from None
    if len(raw) != step * height:
        raise ValidationError('image data length does not match step and height')
    header = message.get('header')
    stamp = header.get('stamp') if isinstance(header, dict) else None
    if not isinstance(stamp, dict):
        raise ValidationError('missing source timestamp')
    sec, nsec = stamp.get('sec', 0), stamp.get('nsec', 0)
    if isinstance(sec, str) and len(sec) <= 19 and re.fullmatch(r'0|[1-9][0-9]*', sec):
        sec = int(sec)
    if type(sec) is not int or not 0 <= sec <= 2**63 - 1 or type(nsec) is not int or not 0 <= nsec < 1_000_000_000:
        raise ValidationError('invalid source timestamp')
    return CameraFrame(topic, width, height, step, encoding, raw, sec * 1_000_000_000 + nsec,
                       'gazebo_header_unverified', arrival_utc, provenance)


def read_once(topic, timeout_s=5):
    """Read one locally advertised gz.msgs.Image or return an unavailable state."""
    if not isinstance(topic, str) or not topic.startswith('/') or any(c.isspace() for c in topic):
        return CameraResult('unavailable', reason='invalid absolute Gazebo topic')
    if not isinstance(timeout_s, (int, float)) or isinstance(timeout_s, bool) or not 0 < timeout_s <= 60:
        return CameraResult('unavailable', reason='timeout must be between 0 and 60 seconds')
    try:
        info = subprocess.run(['gz', 'topic', '-i', '-t', topic], capture_output=True, text=True, timeout=timeout_s)
        section = info.stdout.split('Publishers [Address, Message Type]:', 1)
        section = section[1].split('Subscribers [Address, Message Type]:', 1)[0] if len(section) == 2 else ''
        types = re.findall(r'^\s*\S+,\s*(\S+)\s*$', section, re.MULTILINE)
        if info.returncode or not types or set(types) != {'gz.msgs.Image'}:
            return CameraResult('unavailable', reason='no supported gz.msgs.Image publisher')
        sample = subprocess.run(['gz', 'topic', '-e', '-t', topic, '-n', '1', '--json-output'],
                                capture_output=True, text=True, timeout=timeout_s)
        arrival = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
        if sample.returncode:
            return CameraResult('unavailable', reason='Gazebo image receive failed')
        frame = parse_image(json.loads(sample.stdout), topic=topic, arrival_utc=arrival, provenance='gazebo_transport')
        return CameraResult('available', frame=frame)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return CameraResult('unavailable', reason=f'Gazebo transport unavailable: {type(exc).__name__}')
    except (ValueError, ValidationError):
        return CameraResult('unavailable', reason='malformed or unsupported Gazebo image')
