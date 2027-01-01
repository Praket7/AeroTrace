#!/usr/bin/env python3
"""Bounded read-only smoke capture of an observed Gazebo image and PX4 position stream."""
import argparse
import json
import sys
import time
from datetime import datetime, timezone

from aerotrace.gazebo_camera import CameraStream
from aerotrace.gazebo_pose import read_once as read_pose_once
from aerotrace.telemetry import MavlinkTelemetryReceiver
from aerotrace.native_mission import validate_telemetry_port


CAMERA_TOPIC = "/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image"
POSE_TOPIC = "/world/default/dynamic_pose/info"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera-topic", default=CAMERA_TOPIC)
    parser.add_argument("--pose-topic", default=POSE_TOPIC)
    parser.add_argument("--mavlink-port", type=int, default=14550,
                        help="loopback PX4 GCS telemetry output port (default: 14550)")
    parser.add_argument("--duration", type=float, default=10.0,
                        help="bounded observation window, 0.1 to 60 seconds")
    parser.add_argument("--source-system", type=int, default=1)
    args = parser.parse_args(argv)
    if not 0.1 <= args.duration <= 60:
        parser.error("--duration must be between 0.1 and 60 seconds")
    try:
        validate_telemetry_port(args.mavlink_port)
    except ValueError as exc:
        parser.error(str(exc))

    camera = CameraStream(args.camera_topic, capacity=1, timeout_s=3).start()
    try:
        telemetry = MavlinkTelemetryReceiver(args.mavlink_port, source_system=args.source_system)
    except Exception:
        camera.close()
        raise
    image = position = None
    deadline = time.monotonic() + args.duration
    try:
        while time.monotonic() < deadline and (image is None or position is None):
            if image is None:
                image = camera.receive(timeout=0.05)
            if position is None:
                result = telemetry.recv(timeout=0.05)
                position = result.sample if result is not None else None
            if camera.stats().status == "disconnected":
                break
    finally:
        camera.close()
        stats = telemetry.stats
        telemetry.close()
    pose_result = read_pose_once(args.pose_topic, timeout_s=min(2.0, args.duration))
    report = {
        "schema_version": 1,
        "captured_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "provenance": "native_transport_observation",
        "camera": ({"status": "observed", "topic": image.topic, "message_type": "gz.msgs.Image",
                    "width_px": image.width_px, "height_px": image.height_px,
                    "encoding": image.encoding, "frame_id": image.frame_id,
                    "source_time_ns": image.source_time_ns, "source_clock": image.source_clock,
                    "arrival_utc": image.arrival_utc} if image else
                   {"status": "unavailable", "topic": args.camera_topic,
                    "reason": camera.stats().reason or "no frame before deadline"}),
        "px4_local_position": ({"status": "observed", "message_type": "LOCAL_POSITION_NED",
                    "source_system": position.source_system, "source_component": position.source_component,
                    "frame": position.frame, "source_time_ms": position.source_time_ms,
                    "source_clock": position.source_clock, "position_m": list(position.position_m),
                    "velocity_m_s": list(position.velocity_m_s), "arrival_utc": position.arrival_utc} if position else
                   {"status": "unavailable", "reason": "no LOCAL_POSITION_NED before deadline"}),
        "receiver_stats": stats.__dict__,
        "clock_alignment": "unavailable; Gazebo header time and PX4 time_boot_ms are distinct uncalibrated clocks",
        "gazebo_pose_vector": ({"status": "observed", "topic": args.pose_topic,
                    "message_type": "gz.msgs.Pose_V", "entries": [
                        {"name": pose.name, "position_m": list(pose.position_m),
                         "orientation_xyzw": list(pose.orientation_xyzw),
                         "source_time_ns": pose.source_time_ns, "source_clock": pose.source_clock,
                         "arrival_utc": pose.arrival_utc} for pose in pose_result.poses]} if pose_result.poses else
                   {"status": "unavailable", "topic": args.pose_topic, "reason": pose_result.reason}),
        "policy_input_delivery": "not measured",
        "flight_commands_sent": False,
        "payload_saved": False
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if image and position else 2


if __name__ == "__main__":
    sys.exit(main())
