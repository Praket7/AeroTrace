"""Private raw recorder for an owned, read-only PX4/Gazebo observation run."""
import base64
import importlib
import json
import os
import os
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from queue import Queue, Empty


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def clock_ns(value):
    stamp = value.get('sim') if isinstance(value, dict) else None
    if not isinstance(stamp, dict):
        raise ValueError('gz.msgs.Clock is missing sim timestamp')
    sec, nsec = stamp.get('sec'), stamp.get('nsec', 0)
    if isinstance(sec, str) and sec.isdecimal(): sec = int(sec)
    if isinstance(nsec, str) and nsec.isdecimal(): nsec = int(nsec)
    if type(sec) is not int or type(nsec) is not int or sec < 0 or not 0 <= nsec < 1_000_000_000:
        raise ValueError('invalid gz.msgs.Clock sim timestamp')
    return sec * 1_000_000_000 + nsec


class JsonTopicReader:
    """Bounded JSON-output subscriber for Gazebo protobuf topics."""
    def __init__(self, topic, message_type, *, popen=subprocess.Popen):
        self.topic, self.message_type, self.popen = topic, message_type, popen
        self.queue, self.stop_event, self.process = Queue(maxsize=256), threading.Event(), None
    def start(self):
        info = subprocess.run(['gz', 'topic', '-i', '-t', self.topic], capture_output=True,
                              text=True, timeout=5)
        expected = 'gz.msgs.' + self.message_type.removeprefix('gz.msgs.')
        if info.returncode or expected not in info.stdout:
            raise RuntimeError(f'{self.topic} is not an advertised {expected} topic')
        self.process = self.popen(['gz', 'topic', '-e', '-t', self.topic, '--json-output'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
            env=os.environ.copy())
        self.thread = threading.Thread(target=self._read, daemon=True); self.thread.start()
    def _read(self):
        for line in self.process.stdout:
            if self.stop_event.is_set(): break
            try:
                obj = json.loads(line)
                self.queue.put_nowait(obj)
            except Exception:
                continue
    def receive_available(self):
        rows = []
        while True:
            try: rows.append(self.queue.get_nowait())
            except Empty: return rows
    def close(self):
        self.stop_event.set()
        if self.process and self.process.poll() is None: self.process.terminate()


class NativeMavlinkReader:
    """Loopback MAVLink v2 subscriber retaining only the two requested telemetry types."""
    def __init__(self, port, dialect='common'):
        module = importlib.import_module('pymavlink.dialects.v20.' + dialect)
        self.parser = module.MAVLink(None); self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('127.0.0.1', port)); self.sock.settimeout(0.02)
    def start(self): pass
    def receive_available(self):
        rows = []
        while True:
            try: packet, _ = self.sock.recvfrom(280)
            except (socket.timeout, OSError): return rows
            for msg in self.parser.parse_buffer(packet) or []:
                kind = msg.get_type()
                if kind == 'ATTITUDE_QUATERNION':
                    rows.append({'message_type': kind, 'source_time_ms': int(msg.time_boot_ms),
                        'source_clock': 'px4_boot_ms', 'quaternion_wxyz': [msg.q1, msg.q2, msg.q3, msg.q4],
                        'arrival_utc': utc_now(),
                        'provenance': 'native_mavlink', 'source_system': msg.get_srcSystem(),
                        'source_component': msg.get_srcComponent()})
                elif kind == 'LOCAL_POSITION_NED':
                    rows.append({'message_type': kind, 'source_time_ms': int(msg.time_boot_ms),
                        'source_clock': 'px4_boot_ms', 'position_m': [msg.x, msg.y, msg.z],
                        'velocity_m_s': [msg.vx, msg.vy, msg.vz], 'frame': 'local_ned',
                        'arrival_utc': utc_now(),
                        'provenance': 'native_mavlink', 'source_system': msg.get_srcSystem(),
                        'source_component': msg.get_srcComponent()})
    def close(self): self.sock.close()


class NativeObservationRecorder:
    """Run injected native readers and retain raw evidence outside the repo.

    Camera header stamps are acquisition timestamps in the Gazebo simulation
    clock domain. Arrival-time coincidence is never used to pair PX4 clocks.
    """
    def __init__(self, owner, camera, clock, mavlink, output, *, monotonic=time.monotonic, utc=utc_now):
        self.owner, self.camera, self.clock, self.mavlink = owner, camera, clock, mavlink
        self.output, self.monotonic, self.utc = Path(output), monotonic, utc

    def run(self, duration_s):
        if not 0.1 <= duration_s <= 60:
            raise ValueError('duration_s must be between 0.1 and 60 seconds')
        cameras, clocks, px4, pairs = [], [], [], []
        self.owner.start()
        try:
            if hasattr(self.owner, 'assert_owned_and_running'):
                self.owner.assert_owned_and_running()
            if getattr(self.owner, 'partition', None):
                os.environ['GZ_PARTITION'] = self.owner.partition
            self.camera.start(); self.clock.start(); self.mavlink.start()
            deadline = self.monotonic() + duration_s
            while self.monotonic() < deadline:
                if hasattr(self.owner, 'assert_owned_and_running'):
                    self.owner.assert_owned_and_running()
                frame = self.camera.receive(timeout=0.01)
                if frame is not None:
                    if frame.source_clock != 'gazebo_sim_time_ns':
                        raise ValueError('camera source clock differs from calibration clock domain')
                    cameras.append({'message_type': 'gz.msgs.Image', 'topic': frame.topic,
                        'source_time_ns': frame.source_time_ns, 'source_clock': frame.source_clock,
                        'arrival_utc': frame.arrival_utc, 'frame_id': frame.frame_id,
                        'width_px': frame.width_px, 'height_px': frame.height_px,
                        'step_bytes': frame.step_bytes, 'encoding': frame.encoding,
                        'data_base64': base64.b64encode(frame.data).decode('ascii'),
                        'provenance': frame.provenance})
                    # Both values name the same Gazebo acquisition-time domain.
                    pairs.append({'source_ns': frame.source_time_ns,
                        'sim_time_ns': frame.source_time_ns, 'uncertainty_ns': 0,
                        'method': 'camera header Gazebo simulation timestamp'})
                clocks.extend({'message_type': 'gz.msgs.Clock', 'sim_time_ns': clock_ns(v), 'raw': v}
                              for v in self.clock.receive_available())
                px4.extend(self.mavlink.receive_available())
            if not cameras or not clocks:
                raise ValueError('missing native Gazebo camera or world clock observations')
            clock_times = [row['sim_time_ns'] for row in clocks]
            lower_clock, upper_clock = min(clock_times), max(clock_times)
            pairs = [pair for pair in pairs if lower_clock <= pair['source_ns'] <= upper_clock]
            kinds = {row.get('message_type') for row in px4}
            if not {'ATTITUDE_QUATERNION', 'LOCAL_POSITION_NED'} <= kinds:
                raise ValueError('missing native PX4 ATTITUDE_QUATERNION or LOCAL_POSITION_NED')
            attitude = next(row for row in reversed(px4) if row.get('message_type') == 'ATTITUDE_QUATERNION')
            position = next(row for row in reversed(px4) if row.get('message_type') == 'LOCAL_POSITION_NED')
            if len(pairs) < 5:
                raise ValueError('fewer than five camera stamps within observed Gazebo world-clock interval')
            if any(b['source_ns'] <= a['source_ns'] or b['sim_time_ns'] <= a['sim_time_ns']
                   for a, b in zip(pairs, pairs[1:])):
                raise ValueError('repeated or reversed camera/world-clock pairs are ambiguous')
            evidence = {'evidence_type': 'native_owned_sitl_observation',
                'clock_domain': 'gazebo_sim_time_ns', 'attitude_source': 'PX4_ATTITUDE_QUATERNION',
                'created_utc': self.utc(), 'clock_pairs': pairs,
                'attitude_wxyz': attitude['quaternion_wxyz'],
                'position_ned_m': position['position_m'],
                'samples': {'camera': cameras, 'gazebo_clock': clocks, 'px4': px4},
                'unpaired_camera_frame_count': len(cameras) - len(pairs),
                'flight_commands_sent': False,
                'pairing_note': 'Camera acquisition stamps use Gazebo simulation time. PX4 timestamps are retained raw and are not mapped by arrival coincidence.'}
            self.output.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(evidence, stream, indent=2, sort_keys=True); stream.write('\n')
            return evidence
        finally:
            for resource in (self.mavlink, self.clock, self.camera, self.owner):
                close = getattr(resource, 'close', None)
                if close:
                    close()
