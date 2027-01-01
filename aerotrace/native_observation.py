"""Private raw recorder for an owned, read-only PX4/Gazebo observation run."""
import base64
import importlib
import json
import os
import re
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
    def __init__(self, topic, message_type, *, popen=subprocess.Popen,
                 run=subprocess.run, monotonic=time.monotonic, sleep=time.sleep):
        self.topic, self.message_type, self.popen = topic, message_type, popen
        self.run, self.monotonic, self.sleep = run, monotonic, sleep
        self.queue, self.stop_event, self.process = Queue(maxsize=256), threading.Event(), None
    def start(self, timeout=15.0):
        expected = 'gz.msgs.' + self.message_type.removeprefix('gz.msgs.')
        deadline = self.monotonic() + timeout
        last = 'topic is not advertised'
        while self.monotonic() < deadline:
            try:
                info = self.run(['gz', 'topic', '-i', '-t', self.topic], capture_output=True,
                                text=True, timeout=min(5, max(.1, deadline - self.monotonic())))
            except (subprocess.TimeoutExpired, OSError) as exc:
                last = f'{type(exc).__name__}: {exc}'
                self.sleep(min(.1, max(0, deadline - self.monotonic())))
                continue
            if info.returncode == 0:
                publisher_section = info.stdout.split('Publishers [Address, Message Type]:', 1)
                publisher_section = (publisher_section[1].split('Subscribers [Address, Message Type]:', 1)[0]
                                     if len(publisher_section) == 2 else '')
                advertised = set(re.findall(r'^\s*\S+,\s*(gz\.msgs\.[A-Za-z0-9_]+)\s*$',
                                            publisher_section, re.MULTILINE))
                if expected in advertised:
                    break
                if advertised:
                    last = 'advertised type(s): ' + ', '.join(sorted(advertised))
            else:
                last = (info.stderr or info.stdout or f'gz topic exited {info.returncode}').strip()
            self.sleep(min(.1, max(0, deadline - self.monotonic())))
        else:
            raise TimeoutError(f'timed out after {timeout:g}s waiting for {self.topic} as {expected}; {last}')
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
        # The producer can refill this bounded queue while it is being read.
        # Limit each caller's work so a busy topic cannot starve its deadline.
        for _ in range(self.queue.maxsize):
            try: rows.append(self.queue.get_nowait())
            except Empty: break
        return rows
    def close(self):
        self.stop_event.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try: self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill(); self.process.wait(timeout=2)
        if self.process and hasattr(self, 'thread'):
            self.thread.join(timeout=2)

    def assert_running(self):
        if self.process is not None and self.process.poll() is not None:
            raise RuntimeError(f'Gazebo subscriber for {self.topic} exited with status {self.process.returncode}')


class NativeMavlinkReader:
    """Loopback MAVLink v2 subscriber retaining only the two requested telemetry types."""
    def __init__(self, port, dialect='common', source_system=1, source_component=1,
                 max_datagrams_per_call=64, max_drain_seconds=0.005):
        if type(max_datagrams_per_call) is not int or max_datagrams_per_call < 1:
            raise ValueError('max_datagrams_per_call must be a positive integer')
        if max_drain_seconds <= 0:
            raise ValueError('max_drain_seconds must be positive')
        module = importlib.import_module('pymavlink.dialects.v20.' + dialect)
        self.parser = module.MAVLink(None); self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('127.0.0.1', port)); self.sock.setblocking(False)
        self.source_system, self.source_component = source_system, source_component
        self.max_datagrams_per_call, self.max_drain_seconds = max_datagrams_per_call, max_drain_seconds
    def start(self): pass
    def receive_available(self):
        rows = []
        deadline = time.monotonic() + self.max_drain_seconds
        for _ in range(self.max_datagrams_per_call):
            if time.monotonic() >= deadline: break
            try: packet, _ = self.sock.recvfrom(280)
            except BlockingIOError: break
            except OSError: break
            for msg in self.parser.parse_buffer(packet) or []:
                kind = msg.get_type()
                if (msg.get_srcSystem(), msg.get_srcComponent()) != (self.source_system, self.source_component):
                    continue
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
        return rows
    def close(self): self.sock.close()


class NativeObservationRecorder:
    """Run injected native readers and retain raw evidence outside the repo.

    Camera header stamps are acquisition timestamps in the Gazebo simulation
    clock domain. Arrival-time coincidence is never used to pair PX4 clocks.
    """
    def __init__(self, owner, camera, clock, mavlink, output, *, monotonic=time.monotonic,
                 utc=utc_now, sleep=time.sleep, readiness_timeout_s=30.0):
        self.owner, self.camera, self.clock, self.mavlink = owner, camera, clock, mavlink
        self.output, self.monotonic, self.utc = Path(output), monotonic, utc
        self.sleep, self.readiness_timeout_s = sleep, readiness_timeout_s

    def run(self, duration_s):
        if not 0.1 <= duration_s <= 60:
            raise ValueError('duration_s must be between 0.1 and 60 seconds')
        cameras, clocks, px4 = [], [], []
        dropped = {'camera': 0, 'gazebo_clock': 0, 'px4': 0}
        def bounded_add(rows, values, name, limit):
            for value in values:
                if len(rows) == limit:
                    rows.pop(0); dropped[name] += 1
                rows.append(value)
        self.owner.start()
        try:
            ready_by = self.monotonic() + self.readiness_timeout_s
            if hasattr(self.owner, 'assert_owned_and_running'):
                self.owner.assert_owned_and_running()
            if getattr(self.owner, 'partition', None):
                os.environ['GZ_PARTITION'] = self.owner.partition
            if hasattr(self.camera, 'timeout_s'):
                self.camera.timeout_s = max(0.001, ready_by - self.monotonic())
            if hasattr(self.camera, '_process_alive'):
                self.camera._process_alive = getattr(self.owner, 'assert_owned_and_running', None)
            self.camera.start()
            if isinstance(self.clock, JsonTopicReader):
                remaining = ready_by - self.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f'native observation readiness timed out after {self.readiness_timeout_s:g}s during camera discovery')
                self.clock.start(timeout=remaining)
            else:
                self.clock.start()
            self.mavlink.start()
            first_frame = None
            while self.monotonic() < ready_by:
                if hasattr(self.owner, 'assert_owned_and_running'):
                    self.owner.assert_owned_and_running()
                if hasattr(self.clock, 'assert_running'):
                    self.clock.assert_running()
                if first_frame is None and hasattr(self.camera, 'stats'):
                    camera_state = self.camera.stats()
                    if camera_state.status == 'disconnected':
                        raise RuntimeError(f'Gazebo camera subscriber unavailable: {camera_state.reason}')
                if first_frame is None:
                    first_frame = self.camera.receive(timeout=.02)
                new_clocks = self.clock.receive_available()
                bounded_add(clocks, [{'message_type': 'gz.msgs.Clock', 'sim_time_ns': clock_ns(value), 'raw': value}
                                     for value in new_clocks], 'gazebo_clock', 4096)
                bounded_add(px4, self.mavlink.receive_available(), 'px4', 8192)
                kinds = {row.get('message_type') for row in px4}
                if first_frame is not None and clocks and {'ATTITUDE_QUATERNION', 'LOCAL_POSITION_NED'} <= kinds:
                    break
                self.sleep(.01)
            else:
                missing = []
                if first_frame is None: missing.append('camera frame')
                if not clocks: missing.append('gz.msgs.Clock sample')
                kinds = {row.get('message_type') for row in px4}
                missing.extend(sorted({'ATTITUDE_QUATERNION', 'LOCAL_POSITION_NED'} - kinds))
                raise TimeoutError(f'native observation readiness timed out after {self.readiness_timeout_s:g}s; missing: {", ".join(missing)}. Check Gazebo topics/types, PX4 MAVLink UDP port and source 1/1.')
            def retain_frame(frame):
                if frame is None: return
                if frame.source_clock != 'gazebo_sim_time_ns':
                    raise ValueError('camera source clock differs from Gazebo simulation clock domain')
                bounded_add(cameras, [{'message_type': 'gz.msgs.Image', 'topic': frame.topic,
                    'source_time_ns': frame.source_time_ns, 'source_clock': frame.source_clock,
                    'arrival_utc': frame.arrival_utc, 'frame_id': frame.frame_id,
                    'width_px': frame.width_px, 'height_px': frame.height_px,
                    'step_bytes': frame.step_bytes, 'encoding': frame.encoding,
                    'data_base64': base64.b64encode(frame.data).decode('ascii'),
                    'provenance': frame.provenance}], 'camera', 4096)
            retain_frame(first_frame)
            deadline = self.monotonic() + duration_s
            while self.monotonic() < deadline:
                if hasattr(self.owner, 'assert_owned_and_running'):
                    self.owner.assert_owned_and_running()
                frame = self.camera.receive(timeout=0.01)
                if frame is not None:
                    retain_frame(frame)
                bounded_add(clocks, [{'message_type': 'gz.msgs.Clock', 'sim_time_ns': clock_ns(v), 'raw': v}
                                     for v in self.clock.receive_available()], 'gazebo_clock', 4096)
                bounded_add(px4, self.mavlink.receive_available(), 'px4', 8192)
            clock_times = [row['sim_time_ns'] for row in clocks]
            kinds = {row.get('message_type') for row in px4}
            if not {'ATTITUDE_QUATERNION', 'LOCAL_POSITION_NED'} <= kinds:
                raise ValueError('missing native PX4 ATTITUDE_QUATERNION or LOCAL_POSITION_NED')
            attitude = next(row for row in reversed(px4) if row.get('message_type') == 'ATTITUDE_QUATERNION')
            position = next(row for row in reversed(px4) if row.get('message_type') == 'LOCAL_POSITION_NED')
            evidence = {'evidence_type': 'native_owned_sitl_observation',
                'clock_domain': 'gazebo_sim_time_ns', 'attitude_source': 'PX4_ATTITUDE_QUATERNION',
                'created_utc': self.utc(), 'clock_pairs': [],
                'clock_bounds': {'clock_topic': getattr(self.clock, 'topic', None), 'clock_message_type': 'gz.msgs.Clock',
                    'first_observed_sim_time_ns': min(clock_times), 'last_observed_sim_time_ns': max(clock_times),
                    'sample_count': len(clock_times), 'meaning': 'bounds from observed world-clock samples; not independently paired camera/PX4 measurements'},
                'attitude_wxyz': attitude['quaternion_wxyz'],
                'position_ned_m': position['position_m'],
                'samples': {'camera': cameras, 'gazebo_clock': clocks, 'px4': px4},
                'unpaired_camera_frame_count': len(cameras),
                'dropped_sample_count_by_stream': dropped,
                'flight_commands_sent': False,
                'pairing_note': 'Camera header timestamps and gz.msgs.Clock share Gazebo simulation clock provenance. Clock bounds are measured clock samples; no independent camera-clock pairs or PX4 clock mapping are claimed.'}
            self.output.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(evidence, stream, indent=2, sort_keys=True); stream.write('\n')
            return evidence
        finally:
            failures = []
            for resource in (self.mavlink, self.clock, self.camera, self.owner):
                close = getattr(resource, 'close', None)
                if close:
                    try: close()
                    except Exception as exc: failures.append(exc)
