#!/usr/bin/env python3
"""Capture private raw Gazebo camera/clock and PX4 telemetry from owned local SITL."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.gazebo_camera import CameraStream
from aerotrace.native_mission import OwnedSITL, validate_telemetry_port
from aerotrace.native_observation import JsonTopicReader, NativeMavlinkReader, NativeObservationRecorder


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--px4-dir', required=True, type=Path)
    p.add_argument('--camera-topic', default='/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image')
    p.add_argument('--clock-topic', default='/world/default/clock')
    p.add_argument('--mavlink-port', type=int, default=14550,
                   help='local loopback PX4 telemetry output port (default: 14550)')
    p.add_argument('--dialect', default='common')
    p.add_argument('--duration', type=float, default=10)
    p.add_argument('--output', required=True, type=Path, help='new private JSON evidence path; never overwrite')
    p.add_argument('--log', type=Path, help='optional private SITL log path')
    a = p.parse_args(argv)
    try:
        validate_telemetry_port(a.mavlink_port)
    except ValueError as exc:
        p.error(str(exc))
    if not 0.1 <= a.duration <= 60:
        p.error('duration must be 0.1..60 seconds')
    owner = OwnedSITL(a.px4_dir, log_path=a.log)
    camera = CameraStream(a.camera_topic)
    clock = JsonTopicReader(a.clock_topic, 'gz.msgs.Clock')
    mavlink = NativeMavlinkReader(a.mavlink_port, a.dialect)
    recorder = NativeObservationRecorder(owner, camera, clock, mavlink, a.output)
    try:
        evidence = recorder.run(a.duration)
    except (OSError, RuntimeError, ValueError) as exc:
        p.exit(2, f'native observation failed: {type(exc).__name__}: {exc}\n')
    print(f"captured {len(evidence['samples']['camera'])} camera frames, "
          f"{len(evidence['samples']['gazebo_clock'])} Gazebo clock samples, "
          f"{len(evidence['samples']['px4'])} PX4 samples to {a.output}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
