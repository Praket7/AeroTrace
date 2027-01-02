"""Bounded, one-sample Gazebo camera input; no simulator clock mapping assumed."""
import base64
import binascii
import json
import re
import subprocess
import threading
from queue import Empty, Full, Queue
from dataclasses import dataclass
from datetime import datetime, timezone

from aerotrace.schema import ValidationError

_FORMATS = {'L_INT8': ('mono8', 1), 'RGB_INT8': ('rgb8', 3), 'BGR_INT8': ('bgr8', 3)}
_MAX_BYTES = 64 * 1024 * 1024
# Base64 is the largest field in a valid image. Leave bounded room for protobuf
# JSON metadata and whitespace without allowing an unbounded TextIO.readline().
_MAX_JSON_CHARS = 4 * ((_MAX_BYTES + 2) // 3) + 1024 * 1024
_READ_CHUNK_CHARS = 64 * 1024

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
    frame_id: str | None = None
    coordinate_frame_id: str | None = None

@dataclass(frozen=True)
class CameraInfo:
    topic: str
    width_px: int
    height_px: int
    frame_id: str
    intrinsic_matrix: tuple
    distortion: tuple
    arrival_utc: str
    provenance: str


def parse_camera_info(message, *, topic, arrival_utc, provenance='gazebo_transport'):
    """Validate the bounded protobuf JSON subset used by gz.msgs.CameraInfo."""
    if not isinstance(message, dict) or not isinstance(topic, str) or not topic.startswith('/'):
        raise ValidationError('expected CameraInfo object and absolute topic')
    if provenance != 'gazebo_transport':
        raise ValidationError('camera info must come from Gazebo transport')
    try:
        parsed = datetime.fromisoformat(arrival_utc.replace('Z', '+00:00'))
        width, height = message.get('width'), message.get('height')
        frame = message.get('header', {}).get('data', [])
        frame_id = next((item.get('value', [None])[0] if isinstance(item.get('value'), list) else item.get('value')
                         for item in frame if isinstance(item, dict) and item.get('key') == 'frame_id'), None)
        matrix = message.get('k', message.get('intrinsics', {}).get('k'))
        distortion_block = message.get('distortion', {})
        distortion = distortion_block.get('k', distortion_block.get('coefficients', [])) if isinstance(distortion_block, dict) else []
        if (not arrival_utc.endswith('Z') or parsed.utcoffset() is None or
                type(width) is not int or type(height) is not int or width < 1 or height < 1 or
                not isinstance(frame_id, str) or not frame_id.strip() or
                not isinstance(matrix, list) or len(matrix) != 9 or
                any(isinstance(x, bool) or not isinstance(x, (int, float)) or not __import__('math').isfinite(x) for x in matrix) or
                matrix[0] <= 0 or matrix[4] <= 0 or
                not isinstance(distortion, list) or len(distortion) > 32 or
                any(isinstance(x, bool) or not isinstance(x, (int, float)) or not __import__('math').isfinite(x) for x in distortion)):
            raise ValueError
    except (AttributeError, TypeError, ValueError, StopIteration):
        raise ValidationError('malformed or unsupported Gazebo camera info') from None
    return CameraInfo(topic, width, height, frame_id, tuple(float(x) for x in matrix),
                      tuple(float(x) for x in distortion), arrival_utc, provenance)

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
    aliases = [message[key] for key in ('pixel_format_type', 'pixelFormatType') if key in message]
    if len(aliases) == 2 and aliases[0] != aliases[1]:
        raise ValidationError('conflicting pixel format aliases')
    fmt = aliases[0] if aliases else None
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
    coordinate_frame_id = None
    seq = None
    metadata = header.get('data', [])
    if not isinstance(metadata, list):
        raise ValidationError('invalid header data array')
    seen = {}
    for item in metadata:
        if not isinstance(item, dict) or not isinstance(item.get('key'), str) or 'value' not in item:
            raise ValidationError('invalid header data entry')
        key, value = item['key'], item['value']
        if isinstance(value, list):
            if not value or any(not isinstance(part, str) for part in value):
                raise ValidationError('invalid repeated header data value')
            if len(value) != 1:
                raise ValidationError('expected one header data value')
            value = value[0]
        if not isinstance(value, str) or not value.strip():
            raise ValidationError('invalid header data value')
        if key in ('frame_id', 'seq'):
            if key in seen:
                raise ValidationError(f'duplicate header {key}')
            seen[key] = value
    coordinate_frame_id = seen.get('frame_id')
    seq = seen.get('seq')
    if seq is not None and not re.fullmatch(r'0|[1-9][0-9]*', seq):
        raise ValidationError('invalid header sequence')
    stamp_ns = sec * 1_000_000_000 + nsec
    return CameraFrame(topic, width, height, step, encoding, raw, stamp_ns,
                       'gazebo_sim_time_ns', arrival_utc, provenance,
                       f'{topic}@{seq if seq is not None else stamp_ns}', coordinate_frame_id)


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


def _read_json_line(stream, max_chars):
    """Read one newline-delimited JSON message with bounded retained text."""
    chunks = []
    total = 0
    oversized = False
    while True:
        remaining = max_chars + 1 - total if not oversized else max_chars
        chunk = stream.readline(max(1, min(_READ_CHUNK_CHARS, remaining)))
        if not chunk:
            return (''.join(chunks), oversized) if chunks or oversized else (None, False)
        if oversized:
            if chunk.endswith('\n'):
                return '', True
            continue
        total += len(chunk)
        if total > max_chars:
            chunks.clear()
            oversized = True
            if chunk.endswith('\n'):
                return '', True
        else:
            chunks.append(chunk)
            if chunk.endswith('\n'):
                return ''.join(chunks), False


@dataclass(frozen=True)
class CameraStreamStats:
    received: int
    enqueued: int
    dropped: int
    malformed: int
    status: str
    reason: str | None
    last_malformed_reason: str | None = None


class CameraStream:
    """Continuous local `gz topic` receiver with a bounded drop-newest queue."""

    def __init__(self, topic, *, capacity=2, timeout_s=5, message_type='gz.msgs.Image', popen=subprocess.Popen,
                 run=None, monotonic=__import__('time').monotonic,
                 sleep=__import__('time').sleep, process_alive=None):
        if not isinstance(topic, str) or not topic.startswith('/') or any(c.isspace() for c in topic):
            raise ValueError('topic must be an absolute Gazebo topic')
        if type(capacity) is not int or capacity < 1:
            raise ValueError('capacity must be a positive integer')
        if not isinstance(timeout_s, (int, float)) or isinstance(timeout_s, bool) or not 0 < timeout_s <= 60:
            raise ValueError('timeout must be between 0 and 60 seconds')
        if message_type not in ('gz.msgs.Image', 'gz.msgs.CameraInfo'):
            raise ValueError('unsupported Gazebo camera message type')
        self.topic, self.capacity, self.timeout_s, self.message_type = topic, capacity, timeout_s, message_type
        self._popen, self._run = popen, run or subprocess.run
        self._monotonic, self._sleep = monotonic, sleep
        self._process_alive = process_alive
        self._queue = Queue(maxsize=capacity)
        self._lock = threading.Lock()
        self._process = None
        self._reader = None
        self._stop = threading.Event()
        self._received = self._enqueued = self._dropped = self._malformed = 0
        self._last_malformed_reason = None
        self._status, self._reason = 'stopped', None

    def start(self):
        """Wait boundedly for an Image publisher, then start the JSON subscriber."""
        if self._reader and self._reader.is_alive():
            raise RuntimeError('camera stream already running')
        try:
            deadline = self._monotonic() + self.timeout_s
            last = 'topic is not advertised'
            while self._monotonic() < deadline:
                if self._process_alive is not None:
                    self._process_alive()
                try:
                    info = self._run(['gz', 'topic', '-i', '-t', self.topic], capture_output=True,
                                     text=True, timeout=min(5, max(.1, deadline - self._monotonic())))
                except (subprocess.TimeoutExpired, OSError) as exc:
                    last = f'{type(exc).__name__}: {exc}'
                    self._sleep(min(.1, max(0, deadline - self._monotonic())))
                    continue
                section = info.stdout.split('Publishers [Address, Message Type]:', 1)
                section = section[1].split('Subscribers [Address, Message Type]:', 1)[0] if len(section) == 2 else ''
                types = set(re.findall(r'^\s*\S+,\s*(gz\.msgs\.[A-Za-z0-9_]+)\s*$', section, re.MULTILINE))
                if info.returncode == 0 and types == {self.message_type}:
                    break
                if types:
                    last = 'advertised type(s): ' + ', '.join(sorted(types))
                else:
                    last = (info.stderr or info.stdout or f'gz topic exited {info.returncode}').strip()
                self._sleep(min(.1, max(0, deadline - self._monotonic())))
            else:
                raise TimeoutError(f'timed out after {self.timeout_s:g}s waiting for {self.topic} as {self.message_type}; {last}')
            if self._process_alive is not None:
                self._process_alive()
            self._process = self._popen(['gz', 'topic', '-e', '-t', self.topic, '--json-output'],
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                        bufsize=1)
            self._set_state('connected', None)
            self._reader = threading.Thread(target=self._read_loop, name='aerotrace-camera-reader', daemon=True)
            self._reader.start()
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError, TimeoutError, RuntimeError) as exc:
            self._set_state('disconnected', f'Gazebo camera startup failed: {exc}')
        return self

    def _set_state(self, status, reason):
        with self._lock:
            self._status, self._reason = status, reason

    def _read_loop(self):
        try:
            while not self._stop.is_set():
                line, oversized = _read_json_line(self._process.stdout, _MAX_JSON_CHARS)
                if line is None:
                    break
                if self._stop.is_set():
                    break
                if oversized:
                    self._record_malformed('serialized image message exceeds size limit')
                    continue
                try:
                    message = json.loads(line)
                    arrival = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
                    frame = (parse_image(message, topic=self.topic, arrival_utc=arrival, provenance='gazebo_transport')
                             if self.message_type == 'gz.msgs.Image' else
                             parse_camera_info(message, topic=self.topic, arrival_utc=arrival))
                except (json.JSONDecodeError, ValidationError, ValueError, RecursionError, TypeError) as exc:
                    self._record_malformed(str(exc) or type(exc).__name__)
                    continue
                with self._lock:
                    self._received += 1
                    if isinstance(frame, CameraFrame):
                        frame = CameraFrame(**{**vars(frame), 'frame_id': f'{self.topic}@sample-{self._received}'})
                    try:
                        self._queue.put_nowait(frame)
                        self._enqueued += 1
                    except Full:
                        self._dropped += 1
            if not self._stop.is_set():
                code = self._process.poll()
                self._set_state('disconnected', f'Gazebo image stream ended (exit {code})')
        except (OSError, ValueError) as exc:
            if not self._stop.is_set():
                self._set_state('disconnected', f'Gazebo image stream failed: {type(exc).__name__}')

    def _record_malformed(self, reason):
        with self._lock:
            self._malformed += 1
            self._last_malformed_reason = reason

    def receive(self, timeout=None):
        """Return next queued frame or None when timeout expires / stream is empty."""
        try:
            return self._queue.get(timeout=timeout)
        except Empty:
            return None

    def stats(self):
        with self._lock:
            return CameraStreamStats(self._received, self._enqueued, self._dropped,
                                     self._malformed, self._status, self._reason,
                                     self._last_malformed_reason)

    def close(self):
        """Stop the CLI child and mark the receiver stopped."""
        self._stop.set()
        process = self._process
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        if self._reader is not None:
            self._reader.join(timeout=2)
        self._set_state('stopped', None)

    def __enter__(self):
        return self.start()

    def __exit__(self, *_):
        self.close()
