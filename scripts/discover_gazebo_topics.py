#!/usr/bin/env python3
"""Discover Gazebo Transport topics; sampling camera and pose is opt-in."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aerotrace.gazebo_topics import discover, probe
from aerotrace.schema import ValidationError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=5, help="per-command timeout in seconds")
    parser.add_argument("--probe", action="store_true", help="receive and validate one camera and pose sample")
    parser.add_argument("--camera-topic")
    parser.add_argument("--pose-topic")
    args = parser.parse_args()
    try:
        if args.probe:
            if not args.camera_topic or not args.pose_topic:
                parser.error("--probe requires --camera-topic and --pose-topic")
            result = {"mode": "live_probe", "samples": probe(args.camera_topic, args.pose_topic, args.timeout)}
        else:
            if args.camera_topic or args.pose_topic:
                parser.error("topic selectors require --probe")
            result = {"mode": "discovery_only", "topics": [
                {"name": topic.name, "message_types": topic.message_types, "status": topic.status}
                for topic in discover(args.timeout)]}
        print(json.dumps(result, indent=2))
        return 0
    except (ValidationError, OSError, subprocess.SubprocessError) as exc:
        print(f"Gazebo topic check unavailable: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
