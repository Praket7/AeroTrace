#!/usr/bin/env python3
"""Record observed Gazebo camera and PX4 LOCAL_POSITION_NED streams."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.gazebo_camera import CameraStream
from aerotrace.live_recorder import LiveRecorder
from aerotrace.native_capture import NativeCaptureSession
from aerotrace.native_workstation import NativeWorkstation
from aerotrace.telemetry import MavlinkTelemetryReceiver
from aerotrace.native_mission import validate_telemetry_port
from aerotrace.native_preparation import PreparationError, world_registration


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, help='observed, validated run manifest JSON')
    parser.add_argument('--output-root', required=True)
    parser.add_argument('--camera-topic', required=True)
    parser.add_argument('--camera-info-topic', help='optional gz.msgs.CameraInfo topic for verified matching intrinsics')
    parser.add_argument('--registration', type=Path, help='optional JSON with documented measured world-to-PX4 registration fields')
    parser.add_argument('--mavlink-port', type=int, default=14550)
    parser.add_argument('--dialect', required=True, help='explicit pymavlink v2 dialect')
    parser.add_argument('--system', type=int)
    parser.add_argument('--component', type=int)
    parser.add_argument('--unpaced-sitl', action='store_true',
                        help='accept monotonically advancing PX4 stamps without wall-time age mapping; source age is unverified')
    parser.add_argument('--stale-after', type=float, default=1.0, help='stream freshness threshold in seconds')
    parser.add_argument('--duration', type=float, default=0, help='seconds; zero records until interrupted')
    parser.add_argument('--http-port', type=int, default=8765, help='loopback workstation HTTP port; 0 selects an available port')
    args = parser.parse_args()
    try:
        validate_telemetry_port(args.mavlink_port)
    except ValueError as exc:
        parser.error(str(exc))
    if args.duration < 0 or args.stale_after <= 0 or not 0 <= args.http_port <= 65535:
        parser.error('--duration must be nonnegative, --stale-after positive, and --http-port in 0..65535')
    with open(args.manifest, encoding='utf-8') as stream:
        manifest = json.load(stream)
    registration = None
    if args.registration:
        try:
            raw_registration = json.loads(args.registration.read_text(encoding='utf-8'))
            registration = world_registration(**raw_registration)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            parser.error(f'--registration must contain a valid world_registration document: {exc}')
    camera = CameraStream(args.camera_topic)
    camera_info = CameraStream(args.camera_info_topic, message_type='gz.msgs.CameraInfo') if args.camera_info_topic else None
    telemetry = MavlinkTelemetryReceiver(args.mavlink_port, dialect=args.dialect,
                                          source_system=args.system,
                                          source_component=args.component,
                                          unpaced_sitl=args.unpaced_sitl)
    if args.unpaced_sitl:
        print('WARNING: unpaced SITL clock mode enabled; telemetry source age is unverified (arrival freshness still required).', file=sys.stderr, flush=True)
    recorder = LiveRecorder(args.output_root, manifest, utc_now())
    session = NativeCaptureSession(camera, telemetry, recorder, camera_info=camera_info, registration=registration, stale_after_s=args.stale_after)
    workstation = None
    try:
        session.start()
        workstation = NativeWorkstation(session, port=args.http_port).start()
        print(json.dumps({'workstation_url': f'http://127.0.0.1:{workstation.address[1]}/',
                          'api': f'http://127.0.0.1:{workstation.address[1]}/api/native',
                          'policy_input': 'unavailable until trusted mapping, calibration, and delivery evidence exist'}), flush=True)
        started = time.monotonic()
        last_report = 0.0
        while not args.duration or time.monotonic() - started < args.duration:
            state = session.poll()
            elapsed = time.monotonic() - started
            if elapsed - last_report >= 1.0:
                print(json.dumps({'elapsed_s': round(elapsed, 3), 'streams': state,
                                  'recording_drops': recorder.dropped}, sort_keys=True), flush=True)
                last_report = elapsed
            time.sleep(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        if workstation is not None:
            workstation.close()
        session.close()
        if camera_info is not None:
            camera_info.close()
        telemetry.close()
        recorder.close(utc_now())
    print(json.dumps({'run_directory': str(recorder.path), 'final_streams': session.status(),
                      'recording_drops': recorder.dropped}, sort_keys=True))


if __name__ == '__main__':
    main()
