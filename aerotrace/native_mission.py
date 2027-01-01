"""Safety and evidence primitives for a locally owned PX4 SITL mission."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from datetime import datetime, timezone


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def run_native_capture(*, px4_dir, calibration_path, manifest, output_root,
                       camera_topic, mavlink_port=14555, dialect='common',
                       readiness_timeout_s=30.0, stale_after_s=1.0,
                       owner_factory=None, camera_factory=None,
                       telemetry_factory=None, recorder_factory=None,
                       monotonic=time.monotonic, sleep=time.sleep, utc_now=_utc_now):
    """Own local SITL, require both native streams, record them, and return evidence.

    This is a capture lifecycle only: it sends no flight commands and does not
    claim clock/coordinate alignment or policy-input delivery.
    """
    import json
    from aerotrace.run_manifest import validate_manifest
    from aerotrace.gazebo_camera import CameraStream
    from aerotrace.live_recorder import LiveRecorder
    from aerotrace.native_capture import NativeCaptureSession
    from aerotrace.telemetry import MavlinkTelemetryReceiver

    if not calibration_path or not Path(calibration_path).is_file():
        raise ValueError('explicit calibration file is required before SITL launch')
    calibration = load_calibration(calibration_path)
    if not isinstance(manifest, dict):
        raise ValueError('explicit run manifest object is required')
    validate_manifest(manifest)
    if not camera_topic or not camera_topic.startswith('/'):
        raise ValueError('an absolute local Gazebo camera topic is required')
    if not 1 <= mavlink_port <= 65535:
        raise ValueError('MAVLink port must be in 1..65535')
    if readiness_timeout_s <= 0:
        raise ValueError('readiness timeout must be positive')
    owner_factory = owner_factory or OwnedSITL
    camera_factory = camera_factory or CameraStream
    telemetry_factory = telemetry_factory or MavlinkTelemetryReceiver
    recorder_factory = recorder_factory or LiveRecorder
    owner = owner_factory(px4_dir)
    camera = telemetry = recorder = session = None
    primary_error = None
    sitl_identity = None
    started = utc_now()
    try:
        owner.start()
        sitl_identity = owner.assert_owned_and_running()
        camera = camera_factory(camera_topic)
        telemetry = telemetry_factory(mavlink_port, dialect=dialect,
                                      source_system=1, source_component=1)
        # The receiver's socket is explicitly loopback-bound; reject factories
        # that do not expose and honor the local address contract.
        address = getattr(telemetry, 'address', None)
        if address is not None:
            require_loopback_identity(address, 1, 1)
        recorder = recorder_factory(output_root, manifest, started)
        session = NativeCaptureSession(camera, telemetry, recorder,
                                       stale_after_s=stale_after_s, monotonic=monotonic)
        session.start()
        deadline = monotonic() + readiness_timeout_s
        while monotonic() < deadline:
            owner.assert_owned_and_running()
            state = session.poll()
            if state['camera']['status'] == 'live' and state['telemetry']['status'] == 'live':
                break
            sleep(min(0.01, max(0, deadline - monotonic())))
        else:
            raise TimeoutError('camera and PX4 telemetry did not both become ready')
        ready_utc = utc_now()
    except Exception as exc:
        primary_error = exc
    cleanup_errors = []
    recorder_closed = False
    resources = [(session, ()), (camera, ()), (telemetry, ()),
                 (recorder, (utc_now(),) if recorder is not None else ()), (owner, ())]
    closed_ids = set()
    for resource, close_args in resources:
        if resource is None:
            continue
        if id(resource) in closed_ids:
            continue
        closed_ids.add(id(resource))
        try:
            if resource is recorder:
                resource.close(*close_args)
                recorder_closed = True
            else:
                resource.close()
        except Exception as exc:
            cleanup_errors.append(f'{type(exc).__name__}: {exc}')
    if primary_error is not None:
        if cleanup_errors:
            primary_error.add_note('cleanup errors: ' + '; '.join(cleanup_errors))
        raise primary_error
    result = {
        'schema_version': 1,
        'status': 'capture_ready' if not cleanup_errors else 'capture_incomplete',
        'started_utc': started,
        'ready_utc': ready_utc, 'ended_utc': utc_now(),
        'calibration_sha256': calibration.source_sha256,
        'manifest_run_id': manifest['run_id'],
        'sitl': {**sitl_identity, 'stopped_after_capture': True},
        'streams': {'camera': 'observed_and_recording_started',
                    'px4_local_position_ned': 'observed_and_recording_started'},
        'clock_alignment': 'not established', 'policy_input_delivery': 'not established',
        'flight_commands_sent': False, 'mission_control': 'not run',
        'recording_path': str(recorder.path), 'recording_drops': recorder.dropped,
        'recording_closed': recorder_closed,
        'cleanup_errors': cleanup_errors,
    }
    output = Path(recorder.path) / 'native-capture-result.json'
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return result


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
