"""Safety and evidence primitives for a locally owned PX4 SITL mission."""
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone


DEFAULT_PX4_TELEMETRY_PORT = 14550
CONTROL_SOCKET_PORTS = frozenset((14540, 14580))


def _scenario_launch_env(manifest, scene_path):
    """Verify the selected generated world before launch and expose it to PX4/Gazebo."""
    scenario = manifest.get('scenario_preset')
    if scenario is None:
        if scene_path is not None:
            raise ValueError('scenario scene supplied for a legacy manifest without preset identity')
        return None
    if scene_path is None:
        raise ValueError('scenario-preset run requires its generated scene file before SITL launch')
    path = Path(scene_path).resolve()
    if not path.is_file():
        raise ValueError('scenario-preset scene file is missing before SITL launch')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != scenario['scene_sha256']:
        raise ValueError('scenario-preset scene hash mismatch before SITL launch')
    return {'PX4_GZ_WORLD': path.stem,
            'GZ_SIM_RESOURCE_PATH': str(path.parent)}


def validate_telemetry_port(port):
    """Validate the local PX4 telemetry listener before SITL is launched."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('MAVLink telemetry port must be an integer in 1..65535')
    if port in CONTROL_SOCKET_PORTS:
        raise ValueError('MAVLink telemetry port conflicts with fixed control socket port')
    return port


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _error_text(exc):
    cause = exc.__cause__
    text = f'{type(exc).__name__}: {exc}'
    return text + (f'; caused by {type(cause).__name__}: {cause}' if cause is not None else '')


def _write_durable_json(path, value):
    """Atomically replace a JSON evidence file and sync file plus directory."""
    path = Path(path)
    payload = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode('utf-8')
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _fresh_attitude_transform(attitude, now_monotonic_s, stale_after_s):
    """Build a body-FRD to local-NED rotation only from a fresh PX4 sample."""
    if (not isinstance(attitude, dict) or
            type(now_monotonic_s) not in (int, float) or
            type(attitude.get('received_monotonic_s')) not in (int, float) or
            now_monotonic_s - attitude['received_monotonic_s'] > stale_after_s):
        raise TimeoutError('PX4 attitude is stale or unavailable; visual phase stopped')
    w, x, y, z = attitude['quaternion_wxyz']
    rotation = ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
                (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
                (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))
    from aerotrace.frame_transform import FrameTransform
    return FrameTransform('body_frd', 'local_ned', 'body', 'px4_local_origin',
                          rotation, (0, 0, 0))


def run_native_capture(*, px4_dir, calibration_path, manifest, output_root,
                       camera_topic, mavlink_port=DEFAULT_PX4_TELEMETRY_PORT, dialect='common',
                       readiness_timeout_s=30.0, stale_after_s=1.0,
                       scenario_scene_path=None,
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
    scenario_env = _scenario_launch_env(manifest, scenario_scene_path)
    if not camera_topic or not camera_topic.startswith('/'):
        raise ValueError('an absolute local Gazebo camera topic is required')
    validate_telemetry_port(mavlink_port)
    if readiness_timeout_s <= 0:
        raise ValueError('readiness timeout must be positive')
    owner_factory = owner_factory or OwnedSITL
    camera_factory = camera_factory or CameraStream
    telemetry_factory = telemetry_factory or MavlinkTelemetryReceiver
    recorder_factory = recorder_factory or LiveRecorder
    owner = owner_factory(px4_dir, env=scenario_env) if scenario_env is not None else owner_factory(px4_dir)
    camera = telemetry = recorder = session = None
    primary_error = None
    sitl_identity = None
    started = utc_now()
    try:
        owner.start()
        sitl_identity = owner.assert_owned_and_running()
        camera = camera_factory(camera_topic)
        telemetry = telemetry_factory(mavlink_port, dialect=dialect,
                                      source_system=1, source_component=1,
                                      unpaced_sitl=True)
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
    except BaseException as exc:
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


def run_native_mission(*, px4_dir, calibration_path, manifest, output_root,
                       camera_topic, simulation_opt_in=False, middle_phase='hold',
                       mavlink_port=DEFAULT_PX4_TELEMETRY_PORT, dialect='common', takeoff_height_m=0.6,
                       takeoff_timeout_s=20.0, middle_duration_s=2.0,
                       landing_timeout_s=25.0, stale_after_s=0.5,
                       heartbeat_timeout_s=10.0, readiness_timeout_s=15.0,
                       scenario_scene_path=None,
                       owner_factory=None, camera_factory=None, telemetry_factory=None,
                       recorder_factory=None, launcher_factory=None, monotonic=time.monotonic,
                       sleep=time.sleep, utc_now=_utc_now):
    """Run a bounded, explicitly opted-in native PX4/Gazebo mission.

    All targets are local-NED velocities (m/s). Phase decisions reference the
    most recently delivered native camera frame; altitude transitions use the
    local-NED telemetry position (m). This is simulated-only.
    """
    from aerotrace.run_manifest import validate_manifest, verify_run_manifest
    from aerotrace.gazebo_camera import CameraStream
    from aerotrace.live_recorder import LiveRecorder
    from aerotrace.sitl_control import MissionLauncher, SITLMissionRunner
    from aerotrace.telemetry import MavlinkTelemetryReceiver

    if simulation_opt_in is not True:
        raise PermissionError('mission requires --simulation-only explicit opt-in')
    if middle_phase not in ('hold', 'waypoint', 'visual_track'):
        raise ValueError("middle_phase must be 'hold', 'waypoint', or 'visual_track'")
    if not calibration_path or not Path(calibration_path).is_file():
        raise ValueError('explicit calibration file is required before SITL launch')
    calibration = load_calibration(calibration_path)
    validate_manifest(manifest)
    scenario_env = _scenario_launch_env(manifest, scenario_scene_path)
    if not camera_topic or not camera_topic.startswith('/'):
        raise ValueError('an absolute local Gazebo camera topic is required')
    validate_telemetry_port(mavlink_port)
    for value, name in ((takeoff_height_m, 'takeoff_height_m'),
                        (takeoff_timeout_s, 'takeoff_timeout_s'),
                        (middle_duration_s, 'middle_duration_s'),
                        (landing_timeout_s, 'landing_timeout_s'),
                        (stale_after_s, 'stale_after_s'),
                        (heartbeat_timeout_s, 'heartbeat_timeout_s'),
                        (readiness_timeout_s, 'readiness_timeout_s')):
        if type(value) not in (int, float) or value <= 0:
            raise ValueError(name + ' must be positive')
    owner_factory = owner_factory or OwnedSITL
    camera_factory = camera_factory or CameraStream
    telemetry_factory = telemetry_factory or MavlinkTelemetryReceiver
    recorder_factory = recorder_factory or LiveRecorder
    if launcher_factory is None:
        from aerotrace.sitl_control import open_control_transport
        launcher_factory = lambda: MissionLauncher(open_control_transport())
    # Mission phase transitions use LOCAL_POSITION_NED; disclose that state
    # dependency in the run manifest before the durable recorder is opened.
    manifest = dict(manifest)
    manifest['policy'] = dict(manifest['policy'])
    manifest['policy'].update({'name': 'bounded native mission phase controller',
        'version': '1', 'disclosure': {'inputs': ['camera', 'simulator_state'],
                                      'privileged_simulator_state': True}})
    validate_manifest(manifest)
    Path(output_root).mkdir(parents=True, exist_ok=True)
    owner = owner_factory(px4_dir, env=scenario_env) if scenario_env is not None else owner_factory(px4_dir)
    camera = telemetry = recorder = launcher = runner = None
    evidence = {'status': 'incomplete', 'simulation_only': True, 'phases': [],
                'observed_transitions': [],
                'mode_ack': None, 'mode_observation': None, 'heartbeat': None, 'arm_ack': None,
                'prearm_readiness': None, 'disarm_ack': None,
                'decisions': [], 'sent_setpoints': []}
    started = utc_now()
    try:
        owner.start()
        identity = owner.assert_owned_and_running()
        partition = identity.get('gazebo_partition', getattr(owner, 'partition', None))
        if partition:
            os.environ['GZ_PARTITION'] = partition
        camera = camera_factory(camera_topic)
        if hasattr(camera, 'timeout_s'):
            camera.timeout_s = 30.0
        if hasattr(camera, '_process_alive'):
            camera._process_alive = owner.assert_owned_and_running
        telemetry = telemetry_factory(mavlink_port, dialect=dialect,
                                      source_system=1, source_component=1,
                                      unpaced_sitl=True)
        address = getattr(telemetry, 'address', None)
        if address is not None:
            require_loopback_identity(address, 1, 1)
        recorder = recorder_factory(output_root, manifest, started)
        camera.start()
        camera_state = camera.stats() if hasattr(camera, 'stats') else None
        if camera_state is not None and camera_state.status == 'disconnected':
            raise RuntimeError(f'native camera startup failed: {camera_state.reason}')
        launcher = launcher_factory()
        deadline = monotonic() + 30.0
        latest_frame = latest_sample = None
        latest_frame_seen = latest_sample_seen = None
        while monotonic() < deadline:
            owner.assert_owned_and_running()
            frame = camera.receive(timeout=0)
            received = telemetry.recv(timeout=0)
            if frame is not None:
                latest_frame = frame
                latest_frame_seen = monotonic()
                recorder.record_camera(frame)
            if received is not None and received.sample is not None:
                latest_sample = received.sample
                latest_sample_seen = monotonic()
                recorder.record_telemetry(latest_sample)
            if latest_frame is not None and latest_sample is not None:
                break
            sleep(0.01)
        if latest_frame is None or latest_sample is None:
            raise TimeoutError('native camera and LOCAL_POSITION_NED did not become ready')
        if latest_frame.source_clock != calibration.source_clock:
            raise ValueError('camera source clock does not match explicit calibration')
        if middle_phase == 'visual_track':
            from aerotrace.sitl_visual_controller import SITLVisualController
            visual_controller = SITLVisualController(mode='sitl',
                max_frame_age_ns=int(stale_after_s * 1_000_000_000), max_speed_m_s=0.5)
        else:
            visual_controller = None
        evidence['heartbeat'] = launcher.wait_valid_heartbeat(timeout=heartbeat_timeout_s)
        launcher.start_gcs_heartbeat()
        evidence['gcs_heartbeat'] = launcher.require_recent_gcs_heartbeat()
        runner = SITLMissionRunner(launcher, visual_controller,
            clock_mapper=lambda clock, stamp: calibration.map_time(clock, stamp),
            velocity_transform=calibration.transform,
            stale_after_ns=int(stale_after_s * 1_000_000_000)).start()
        evidence['mode_ack'] = runner.activate()
        evidence['mode_observation'] = 'offboard_reported'
        evidence['observed_transitions'].append({'transition': 'offboard_reported',
            'evidence': 'PX4 system 1 component 1 HEARTBEAT custom mode'})
        position_deadline = monotonic() + readiness_timeout_s
        position_received = False
        while monotonic() < position_deadline:
            owner.assert_owned_and_running()
            received = telemetry.recv(timeout=min(0.1, max(0, position_deadline - monotonic())))
            if received is not None and received.sample is not None:
                latest_sample = received.sample
                latest_sample_seen = monotonic()
                recorder.record_telemetry(latest_sample)
                position_received = True
                break
        if not position_received:
            raise TimeoutError(f'PX4 prearm readiness timed out after {readiness_timeout_s:g}s; '
                               'no fresh LOCAL_POSITION_NED sample')
        evidence['prearm_readiness'] = launcher.wait_prearm_readiness(
            latest_sample.position_m, timeout=readiness_timeout_s)
        evidence['gcs_heartbeat'] = launcher.require_recent_gcs_heartbeat()
        evidence['arm_ack'] = launcher.arm_simulation(simulation_opt_in=True)
        evidence['observed_transitions'].append({'transition': 'armed',
            'evidence': 'PX4 system 1 component 1 accepted COMMAND_ACK'})

        def command(phase, velocity, sample):
            nonlocal latest_frame, latest_frame_seen, latest_sample_seen
            wait_deadline = monotonic() + min(0.25, stale_after_s)
            frame = None
            while monotonic() < wait_deadline:
                owner.assert_owned_and_running()
                frame = camera.receive(timeout=0)
                received = telemetry.recv(timeout=0)
                now = monotonic()
                if frame is not None:
                    recorder.record_camera(frame)
                    latest_frame_seen = now
                if received is not None and received.sample is not None:
                    sample = received.sample
                    recorder.record_telemetry(sample)
                    latest_sample_seen = now
                if (frame is not None and latest_sample_seen is not None and
                        now - latest_sample_seen <= stale_after_s):
                    break
                sleep(0.005)
            if frame is None or latest_frame_seen is None or latest_sample_seen is None:
                if latest_frame is not None:
                    stopped = runner.command_velocity((0.0, 0.0, 0.0), phase='camera_stream_lost',
                                                       input_frame_id=latest_frame.frame_id)
                    evidence['decisions'].append({**stopped, 'status': 'camera_stream_lost'})
                raise TimeoutError('camera or telemetry stream became stale; stopping setpoints')
            if monotonic() - latest_frame_seen > stale_after_s or monotonic() - latest_sample_seen > stale_after_s:
                stopped = runner.command_velocity((0.0, 0.0, 0.0), phase='camera_or_telemetry_stale',
                                                   input_frame_id=latest_frame.frame_id)
                evidence['decisions'].append({**stopped, 'status': 'stale_input'})
                raise TimeoutError('camera or telemetry stream became stale; stopping setpoints')
            if frame.source_clock != calibration.source_clock:
                raise ValueError('camera source clock changed during mission')
            mapped_frame_ns = calibration.map_time(frame.source_clock, frame.source_time_ns)
            if (latest_frame is not None and frame.source_time_ns <= latest_frame.source_time_ns):
                raise TimeoutError('camera source timestamp stopped advancing; stopping setpoints')
            if phase == 'visual_track':
                attitude = getattr(telemetry, 'latest_attitude', None)
                try:
                    attitude_transform = _fresh_attitude_transform(attitude, monotonic(), stale_after_s)
                except TimeoutError:
                    stopped = runner.command_velocity((0.0, 0.0, 0.0), phase='attitude_stale',
                                                       input_frame_id=frame.frame_id)
                    evidence['decisions'].append({**stopped, 'status': 'stale_attitude'})
                    raise
                decision = runner.update(frame, now_source_ns=frame.source_time_ns,
                    now_clock=frame.source_clock, velocity_transform=attitude_transform,
                    attitude_received_monotonic_s=attitude['received_monotonic_s'])
                decision['phase'] = phase
            else:
                decision = runner.command_velocity(velocity, phase=phase,
                                                   input_frame_id=frame.frame_id)
            evidence['decisions'].append({**decision, 'frame_source_time_ns': frame.source_time_ns,
                'frame_source_clock': frame.source_clock,
                'mapped_sim_time_ns': mapped_frame_ns,
                'frame_provenance': frame.provenance})
            latest_frame = frame
            return sample

        baseline_down = latest_sample.position_m[2]
        takeoff_deadline = monotonic() + takeoff_timeout_s
        while -latest_sample.position_m[2] + baseline_down < takeoff_height_m:
            if monotonic() >= takeoff_deadline:
                raise TimeoutError('takeoff altitude transition was not observed')
            latest_sample = command('takeoff', (0.0, 0.0, -0.35), latest_sample)
            evidence['phases'].append('takeoff')
            sleep(0.05)
        evidence['observed_transitions'].append({'transition': 'takeoff_altitude_reached',
            'target_height_m': float(takeoff_height_m),
            'observed_height_m': float(baseline_down - latest_sample.position_m[2]),
            'telemetry_frame': 'local_ned', 'telemetry_source_time_ms': latest_sample.source_time_ms})
        latest_sample = command(middle_phase, ((0.2, 0.0, 0.0) if middle_phase == 'waypoint'
                                               else (0.0, 0.0, 0.0)), latest_sample)
        hold_until = monotonic() + middle_duration_s
        while monotonic() < hold_until:
            latest_sample = command(middle_phase, ((0.2, 0.0, 0.0) if middle_phase == 'waypoint'
                                                   else (0.0, 0.0, 0.0)), latest_sample)
            sleep(0.05)
        evidence['phases'].append(middle_phase + '_observed')
        evidence['observed_transitions'].append({'transition': middle_phase + '_complete',
            'duration_s': float(middle_duration_s), 'basis': 'monotonic mission deadline'})
        # PX4 publishes landed state only after explicitly requesting this stream.
        launcher.request_landed_state(timeout=min(2.0, landing_timeout_s))
        # Hand control to PX4's normal autonomous Land mode. Keep only a zero
        # Offboard setpoint stream alive until the mode is independently seen.
        land_ack = launcher.request_land()
        evidence['land_mode_ack'] = land_ack
        evidence['observed_transitions'].append({'transition': 'px4_land_command_accepted',
            'command': 'MAV_CMD_NAV_LAND', 'ack': land_ack})
        landing_started = monotonic()
        land_deadline = monotonic() + landing_timeout_s
        land_mode_observed = False
        while True:
            if monotonic() >= land_deadline:
                status = launcher.last_status_text[-1] if launcher.last_status_text else 'no PX4 STATUSTEXT'
                raise TimeoutError('PX4 did not report AUTO_LAND and fresh ON_GROUND before '
                                    f'landing timeout; latest PX4 status: {status}')
            if not land_mode_observed:
                latest_sample = command('land_handoff', (0.0, 0.0, 0.0), latest_sample)
                observed = launcher.poll_reported_land(timeout=0.01)
                if observed is not None:
                    land_mode_observed = True
                    evidence['mode_observation'] = 'auto_land_reported'
                    evidence['observed_transitions'].append({'transition': 'px4_auto_land_reported',
                        'evidence': 'PX4 system 1 component 1 heartbeat custom mode', **observed})
                    runner.stop_setpoints()
            altitude_m = baseline_down - latest_sample.position_m[2]
            landed = launcher.poll_landed_state(stale_after_s=stale_after_s, timeout_s=0.01)
            if (land_mode_observed and landed is not None and landed['landed_state'] == 1 and
                    landed['received_monotonic_s'] >= landing_started):  # MAV_LANDED_STATE_ON_GROUND
                evidence['observed_transitions'].append({'transition': 'px4_on_ground',
                    'evidence': 'fresh EXTENDED_SYS_STATE from PX4 system 1 component 1',
                    'received_monotonic_s': landed['received_monotonic_s'],
                    'age_s': landed['age_s'], 'landed_state': landed['landed_state']})
                break
            sleep(0.05)
        evidence['disarm_ack'] = launcher.arm_simulation(simulation_opt_in=True, arm=False)
        evidence['observed_transitions'].append({'transition': 'disarmed',
            'evidence': 'PX4 system 1 component 1 accepted COMMAND_ACK'})
        evidence['phases'].extend(['takeoff_observed', 'landing_observed'])
        evidence['status'] = 'simulated_mission_complete'
        evidence['sitl'] = identity
    finally:
        import sys
        active_error = sys.exc_info()[1]
        had_primary_error = active_error is not None
        if active_error is not None:
            evidence['primary_error'] = _error_text(active_error)
            evidence['status'] = 'incomplete'
        cleanup_errors = []
        if runner is not None:
            try:
                runner.close()
            except Exception as exc:
                cleanup_errors.append('runner: ' + _error_text(exc))
                try:
                    launcher.close()
                except Exception as nested:
                    cleanup_errors.append('launcher: ' + _error_text(nested))
            evidence['sent_setpoints'] = list(runner.sent_setpoints)
        elif launcher is not None:
            try:
                launcher.close()
            except Exception as exc:
                cleanup_errors.append(f'launcher: {type(exc).__name__}: {exc}')
        if camera is not None:
            try:
                camera.close()
            except Exception as exc:
                cleanup_errors.append(f'camera: {type(exc).__name__}: {exc}')
        if telemetry is not None:
            try:
                telemetry.close()
            except Exception as exc:
                cleanup_errors.append(f'telemetry: {type(exc).__name__}: {exc}')
        recorder_closed = False
        if recorder is not None:
            try:
                recorder.close(utc_now())
                recorder_closed = True
            except Exception as exc:
                cleanup_errors.append('recorder close: ' + _error_text(exc))
            run_path = Path(recorder.path)
            try:
                if not recorder_closed:
                    raise RuntimeError('recorder did not close successfully')
                verify_run_manifest(run_path / 'manifest.json')
                events_path = run_path / 'events.jsonl'
                if not events_path.is_file():
                    raise FileNotFoundError('required events.jsonl artifact is missing')
                recorded_frames = {row['frame_id'] for row in
                    (json.loads(line) for line in events_path.read_text(encoding='utf-8').splitlines())
                    if row.get('kind') == 'camera' and isinstance(row.get('frame_id'), str)}
                unrecorded = {row['input_frame_id'] for row in evidence['decisions']}
                if not unrecorded.issubset(recorded_frames):
                    raise ValueError('mission action references a frame absent from camera recording')
                evidence['manifest_verified'] = True
            except Exception as exc:
                evidence['manifest_verified'] = False
                cleanup_errors.append(f'recorder/manifest: {type(exc).__name__}: {exc}')
        try:
            owner.close()
        except Exception as exc:
            cleanup_errors.append(f'owned SITL: {type(exc).__name__}: {exc}')
        if recorder is not None:
            evidence['recording_path'] = str(recorder.path)
            if cleanup_errors:
                evidence['status'] = 'incomplete'
            evidence['cleanup_errors'] = cleanup_errors
            try:
                _write_durable_json(Path(recorder.path) / 'native-mission-evidence.json', evidence)
            except Exception as exc:
                cleanup_errors.append(f'evidence write: {type(exc).__name__}: {exc}')
        if cleanup_errors and not had_primary_error:
            raise RuntimeError('mission cleanup failed: ' + '; '.join(cleanup_errors))
    return evidence


@dataclass(frozen=True)
class NativeCalibration:
    """Explicit source-clock mapping and body-FRD to local-NED transform."""
    source_clock: str
    offset_ns: int
    transform: object
    source_sha256: str
    slope: float = 1.0

    def map_time(self, source_clock, source_ns):
        if source_clock != self.source_clock or type(source_ns) is not int:
            raise ValueError('source clock does not match declared calibration')
        mapped = round(self.slope * source_ns + self.offset_ns)
        if mapped < 0:
            raise ValueError('clock calibration maps to a negative simulation time')
        return mapped


def load_calibration(path):
    """Load a versioned calibration file; no identity/default calibration exists."""
    import hashlib
    from aerotrace.frame_transform import FrameTransform
    raw = Path(path).read_bytes()
    value = json.loads(raw)
    if type(value.get('schema_version')) is not int or value.get('schema_version') != 1:
        raise ValueError('calibration schema_version must be 1')
    clock = value.get('clock')
    transform = value.get('velocity_transform')
    if not isinstance(clock, dict) or not isinstance(transform, dict):
        raise ValueError('calibration requires clock and velocity_transform objects')
    mapping = clock.get('mapping')
    if mapping not in ('offset_ns', 'shared_clock_identity') or not isinstance(clock.get('source_clock'), str) or not clock['source_clock'].strip():
        raise ValueError('clock.mapping must be offset_ns or shared_clock_identity with an explicit source_clock')
    if type(clock.get('offset_ns')) is not int:
        raise ValueError('clock.offset_ns must be an integer')
    if type(clock.get('sample_count')) is not int or clock['sample_count'] < 5:
        raise ValueError('clock.sample_count must include at least five observations')
    if mapping == 'shared_clock_identity':
        bounds = clock.get('observed_bounds_ns')
        if (clock['offset_ns'] != 0 or clock.get('slope') != 1.0 or
                clock.get('uncertainty_ns') is not None or
                not isinstance(bounds, list) or len(bounds) != 2 or
                any(type(v) is not int or v < 0 for v in bounds) or bounds[1] < bounds[0] or
                type(clock.get('clock_sample_count')) is not int or clock['clock_sample_count'] < 2 or
                type(clock.get('sample_count')) is not int or clock['sample_count'] < 5 or
                not isinstance(clock.get('uncertainty_semantics'), str) or 'unquantified' not in clock['uncertainty_semantics']):
            raise ValueError('shared_clock_identity requires slope 1, offset 0, observed bounds, sample counts, and unquantified uncertainty')
    elif (type(clock.get('uncertainty_ns')) is not int or clock['uncertainty_ns'] <= 0 or
          not isinstance(clock.get('uncertainty_semantics'), str) or not clock['uncertainty_semantics'].strip()):
        raise ValueError('offset_ns mapping requires positive measured uncertainty_ns and its semantics')
    evidence = value.get('raw_evidence')
    if (not isinstance(evidence, dict) or not isinstance(evidence.get('sha256'), str) or
            not re.fullmatch(r'[0-9a-f]{64}', evidence['sha256'])):
        raise ValueError('calibration requires raw_evidence SHA-256 metadata')
    required = ('source_origin', 'target_origin', 'rotation', 'translation_m')
    if any(key not in transform for key in required):
        raise ValueError('velocity_transform missing ' + ', '.join(k for k in required if k not in transform))
    frame = FrameTransform('body_frd', 'local_ned', transform['source_origin'],
                           transform['target_origin'], transform['rotation'],
                           transform['translation_m'])
    slope = clock.get('slope', 1.0)
    if isinstance(slope, bool) or not isinstance(slope, (int, float)) or not math.isfinite(slope) or slope <= 0:
        raise ValueError('clock.slope must be a finite positive number')
    return NativeCalibration(clock['source_clock'], clock['offset_ns'], frame,
                             hashlib.sha256(raw).hexdigest(), float(slope))


class OwnedSITL:
    """Own and reap only the uniquely partitioned process group started here."""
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
        self.run_id = uuid.uuid4().hex

    def start(self):
        if self.process is not None:
            raise RuntimeError('SITL process is already owned')
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log = self.log_path.open('ab', buffering=0)
        launch_env = os.environ.copy()
        if self.env is not None:
            launch_env.update(self.env)
        self.partition = 'aerotrace-' + self.run_id
        launch_env['GZ_PARTITION'] = self.partition
        launch_env['AEROTRACE_OWNER_ID'] = self.run_id
        try:
            self.process = self._popen(self.command, cwd=str(self.px4_dir), env=launch_env,
                                       stdin=subprocess.PIPE, stdout=self._log,
                                       stderr=subprocess.STDOUT, start_new_session=(os.name == 'posix'))
        except BaseException:
            if self._log is not None:
                self._log.close()
                self._log = None
            raise
        return self

    def assert_owned_and_running(self):
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError('owned PX4 SITL launch is not running')
        if Path(self.px4_dir).resolve() != self.px4_dir:
            raise RuntimeError('owned PX4 working directory identity changed')
        return {'pid': self.process.pid, 'command': list(self.command),
                'working_directory': str(self.px4_dir), 'ownership': 'harness_spawned_process_group',
                'owner_id': self.run_id, 'gazebo_partition': self.partition,
                'process_group_id': self.process.pid if os.name == 'posix' else None}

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
