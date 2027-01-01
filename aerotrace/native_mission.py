"""Safety and evidence primitives for a locally owned PX4 SITL mission."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import signal
import subprocess
import time


@dataclass(frozen=True)
class NativeCalibration:
    """Explicit source-clock mapping and body-FRD to local-NED transform."""
    source_clock: str
    offset_ns: int
    transform: object
    source_sha256: str

    def map_time(self, source_clock, source_ns):
        if source_clock != self.source_clock or type(source_ns) is not int:
            raise ValueError('source clock does not match declared calibration')
        mapped = source_ns + self.offset_ns
        if mapped < 0:
            raise ValueError('clock calibration maps to a negative simulation time')
        return mapped


def load_calibration(path):
    """Load a versioned calibration file; no identity/default calibration exists."""
    import hashlib
    from aerotrace.frame_transform import FrameTransform
    raw = Path(path).read_bytes()
    value = json.loads(raw)
    if value.get('schema_version') != 1:
        raise ValueError('calibration schema_version must be 1')
    clock = value.get('clock')
    transform = value.get('velocity_transform')
    if not isinstance(clock, dict) or not isinstance(transform, dict):
        raise ValueError('calibration requires clock and velocity_transform objects')
    if clock.get('mapping') != 'offset_ns' or not isinstance(clock.get('source_clock'), str):
        raise ValueError('clock.mapping must be offset_ns with an explicit source_clock')
    if type(clock.get('offset_ns')) is not int:
        raise ValueError('clock.offset_ns must be an integer')
    required = ('source_origin', 'target_origin', 'rotation', 'translation_m')
    if any(key not in transform for key in required):
        raise ValueError('velocity_transform missing ' + ', '.join(k for k in required if k not in transform))
    frame = FrameTransform('body_frd', 'local_ned', transform['source_origin'],
                           transform['target_origin'], transform['rotation'],
                           transform['translation_m'])
    return NativeCalibration(clock['source_clock'], clock['offset_ns'], frame,
                             hashlib.sha256(raw).hexdigest())


class OwnedSITL:
    """Own and reap only the process group started by this harness."""
    def __init__(self, px4_dir, *, command=None, env=None, log_path=None, popen=subprocess.Popen):
        self.px4_dir = Path(px4_dir).resolve()
        if not (self.px4_dir / 'Makefile').is_file():
            raise ValueError('PX4 checkout Makefile not found')
        self.command = command or ['make', 'px4_sitl', 'gz_x500_mono_cam']
        if self.command != ['make', 'px4_sitl', 'gz_x500_mono_cam']:
            raise ValueError('only the pinned local Gazebo camera SITL launch is supported')
        self.env = env
        self.log_path = Path(log_path) if log_path else None
        self._popen = popen
        self.process = None
        self._log = None

    def start(self):
        if self.process is not None:
            raise RuntimeError('SITL process is already owned')
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log = self.log_path.open('ab', buffering=0)
        self.process = self._popen(self.command, cwd=str(self.px4_dir), env=self.env,
                                   stdin=subprocess.DEVNULL, stdout=self._log,
                                   stderr=subprocess.STDOUT, start_new_session=(os.name == 'posix'))
        return self

    def assert_owned_and_running(self):
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError('owned PX4 SITL launch is not running')
        if Path(self.px4_dir).resolve() != self.px4_dir:
            raise RuntimeError('owned PX4 working directory identity changed')
        return {'pid': self.process.pid, 'command': list(self.command),
                'working_directory': str(self.px4_dir), 'ownership': 'harness_spawned_process_group'}

    def close(self, grace_s=5):
        process = self.process
        try:
            if process is not None and process.poll() is None:
                if os.name == 'posix':
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                else:
                    process.terminate()
                try:
                    process.wait(timeout=grace_s)
                except subprocess.TimeoutExpired:
                    if os.name == 'posix':
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    else:
                        process.kill()
                    process.wait()
        finally:
            if self._log is not None:
                self._log.close()
                self._log = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *_):
        self.close()


def require_loopback_identity(address, system, component):
    """Reject remote endpoints and non-PX4 MAVLink source identities."""
    if (not isinstance(address, (tuple, list)) or len(address) < 2
            or address[0] not in ('127.0.0.1', '::1')):
        raise ValueError('MAVLink peer must be IPv4/IPv6 loopback')
    if system != 1 or component != 1:
        raise ValueError('expected PX4 SITL MAVLink identity system=1 component=1')
    return True
