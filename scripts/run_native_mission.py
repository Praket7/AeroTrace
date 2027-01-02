#!/usr/bin/env python3
"""Start owned local PX4/Gazebo SITL and record camera plus PX4 telemetry readiness."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.native_mission import run_native_capture, run_native_mission


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--px4-dir', required=True, help='local PX4 checkout containing Makefile')
    parser.add_argument('--calibration', required=True, help='explicit version 1 calibration JSON')
    parser.add_argument('--manifest', required=True, help='validated AeroTrace run manifest JSON')
    parser.add_argument('--scenario-scene', help='generated scene.sdf matching scenario_preset identity')
    parser.add_argument('--output-root', required=True)
    parser.add_argument('--camera-topic', required=True)
    parser.add_argument('--mavlink-port', type=int, default=14550,
                        help='local loopback PX4 telemetry listener (default: pinned GCS stream 14550)')
    parser.add_argument('--dialect', required=True, help='explicit pymavlink v2 dialect')
    parser.add_argument('--readiness-timeout', type=float, default=30.0, help='seconds')
    parser.add_argument('--stale-after', type=float, default=1.0, help='stream freshness threshold in seconds')
    parser.add_argument('--heartbeat-timeout', type=float, default=10.0,
                        help='seconds to wait for a valid PX4 heartbeat before setpoints')
    parser.add_argument('--simulation-only', action='store_true',
                        help='explicitly authorize simulated takeoff, setpoints and landing')
    parser.add_argument('--mission-phase', choices=('hold', 'waypoint', 'visual_track'), default='hold')
    parser.add_argument('--takeoff-height-m', type=float, default=0.6)
    parser.add_argument('--middle-duration', type=float, default=2.0, help='seconds')
    args = parser.parse_args(argv)
    try:
        with open(args.manifest, encoding='utf-8') as stream:
            manifest = json.load(stream)
        common = dict(px4_dir=args.px4_dir, calibration_path=args.calibration,
                      manifest=manifest, output_root=args.output_root,
                      camera_topic=args.camera_topic, mavlink_port=args.mavlink_port,
                      dialect=args.dialect, stale_after_s=args.stale_after)
        if args.scenario_scene:
            common['scenario_scene_path'] = args.scenario_scene
        if args.simulation_only:
            result = run_native_mission(**common, simulation_opt_in=True,
                middle_phase=args.mission_phase, takeoff_height_m=args.takeoff_height_m,
                middle_duration_s=args.middle_duration, heartbeat_timeout_s=args.heartbeat_timeout)
        else:
            result = run_native_capture(**common, readiness_timeout_s=args.readiness_timeout)
    except Exception as exc:
        cause = exc.__cause__
        detail = f'{type(exc).__name__}: {exc}'
        if cause is not None:
            detail += f' (caused by {type(cause).__name__}: {cause})'
        parser.exit(2, f'native capture failed: {detail}\n')
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
