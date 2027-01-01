#!/usr/bin/env python3
"""Check the pinned AeroTrace PX4/Gazebo prerequisites and optional live topics."""

import argparse
import base64
import binascii
import math
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "environment.json").read_text())


def run(args, timeout=12):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
        return result.returncode, (result.stdout + result.stderr).strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def check_python():
    expected = MANIFEST["python"]
    actual = ".".join(str(part) for part in sys.version_info[:3])
    ok = actual == expected and sys.version_info.releaselevel == "final"
    print(f"{'PASS' if ok else 'FAIL'} Python: {platform.python_version()}; expected {expected} (preflight interpreter)")
    return ok


def check_host():
    system, arch = platform.system(), platform.machine()
    version = platform.mac_ver()[0]
    expected = MANIFEST["platform"]
    ok = system == "Darwin" and arch == expected["architecture"]
    minor = re.match(r"^(\d+)\.(\d+)", version)
    supported_release = bool(minor and int(minor[1]) == 15)
    host_ok = ok and supported_release
    print(f"{'PASS' if host_ok else 'FAIL'} host: {system} {version or 'unknown'} {arch}; documented binary target is macOS 15 Sequoia arm64")
    return host_ok


def check_gazebo():
    code, output = run(["gz", "sim", "--versions"])
    version = re.search(r"(?:^|\n)(\d+)\.(\d+)\.\d+", output)
    ok = code == 0 and version is not None and int(version[1]) == MANIFEST["gazebo"]["gz_sim_major"]
    print(f"{'PASS' if ok else 'FAIL'} Gazebo Harmonic gz-sim 8.x: {output or 'gz sim --versions unavailable'}")
    return ok


def check_px4(path):
    if not path:
        print("BLOCKED PX4 checkout: pass --px4-dir; source revision cannot be inferred safely")
        return False
    repo = Path(path).expanduser()
    code, revision = run(["git", "-C", str(repo), "describe", "--tags", "--exact-match"])
    code_head, head = run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"])
    code_target, _ = run(["make", "-C", str(repo), "-n", MANIFEST["px4"]["sitl_target"]])
    code_commit, commit = run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"])
    pinned = (code == 0 and revision.strip() == MANIFEST["px4"]["ref"] and
              code_commit == 0 and commit.startswith(MANIFEST["px4"]["commit"]))
    code_submodules, submodules = run(["git", "-C", str(repo), "submodule", "status"])
    submodules_ok = code_submodules == 0 and bool(submodules) and all(
        line and line[0] == " " for line in submodules.splitlines()
    )
    target = code_target == 0
    print(f"{'PASS' if pinned else 'FAIL'} PX4 ref: {revision or 'untagged'} (HEAD {head or 'unknown'}); expected {MANIFEST['px4']['ref']} at {MANIFEST['px4']['commit']}")
    print(f"{'PASS' if submodules_ok else 'FAIL'} PX4 submodules: {'initialized at pinned revisions' if submodules_ok else 'missing, modified, or unavailable'}")
    print(f"{'PASS' if target else 'FAIL'} PX4 SITL make target: {'available' if target else 'unavailable'}")
    return pinned and submodules_ok and target


def run_stdout(args, timeout):
    """Keep diagnostics separate from machine-readable stdout."""
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def valid_payload(label, output):
    try:
        message = json.loads(output)
        if not isinstance(message, dict):
            return False
        if label == "camera":
            width, height, step = (message.get(k) for k in ("width", "height", "step"))
            if not all(type(v) is int and v > 0 for v in (width, height, step)):
                return False
            data = base64.b64decode(message.get("data", ""), validate=True)
            return len(data) == step * height and step >= width
        pose = message.get("pose")
        if not isinstance(pose, dict):
            return False
        position, orientation = pose.get("position"), pose.get("orientation")
        if not isinstance(position, dict) or not isinstance(orientation, dict):
            return False
        def components(value, keys):
            values = [value.get(key, 0) for key in keys]
            if not all(type(v) in (int, float) and math.isfinite(v) for v in values):
                raise ValueError("invalid component")
            return values
        components(position, "xyz")
        quaternion = components(orientation, "xyzw")
        return abs(sum(v * v for v in quaternion) - 1.0) < 0.01
    except (ValueError, TypeError, binascii.Error, OverflowError):
        return False


def check_live(camera_topic, telemetry_topic):
    if not camera_topic or not telemetry_topic:
        print("BLOCKED live topics: supply --camera-topic and --telemetry-topic from the running SITL's `gz topic -l` output")
        return False
    if camera_topic == telemetry_topic:
        print("FAIL LIVE topics: camera and telemetry topics must be distinct")
        return False
    code, listing, _ = run_stdout(["gz", "topic", "-l"], timeout=5)
    topics = set(listing.splitlines())
    if code != 0 or not topics:
        print(f"FAIL LIVE Gazebo Transport discovery: no topics from `gz topic -l` (exit {code})")
        return False
    passed = True
    for label, topic, expected in (("camera", camera_topic, "gz.msgs.Image"),
                                   ("telemetry", telemetry_topic, "gz.msgs.Odometry")):
        if topic not in topics:
            print(f"FAIL LIVE {label} topic not advertised: {topic}")
            passed = False
            continue
        code, info, _ = run_stdout(["gz", "topic", "-i", "-t", topic], timeout=5)
        publisher_section = info.split("Publishers [Address, Message Type]:", 1)
        publisher_section = publisher_section[1].split("Subscribers [Address, Message Type]:", 1)[0] if len(publisher_section) == 2 else ""
        types = re.findall(r"^\s*\S+,\s*(\S+)\s*$", publisher_section, re.MULTILINE)
        if code != 0 or not types or set(types) != {expected}:
            print(f"FAIL LIVE {label} type on {topic}: expected {expected}; observed {', '.join(types) or 'none'}")
            passed = False
            continue
        code, output, _ = run_stdout(["gz", "topic", "-e", "-t", topic, "-n", "1", "--json-output"], timeout=15)
        ok = code == 0 and valid_payload(label, output)
        print(f"{'PASS' if ok else 'FAIL'} LIVE {label} message on {topic}: {'valid ' + expected + ' payload' if ok else 'no valid payload received'}")
        passed &= ok
    return passed


def check_fixture(path):
    sample = json.loads(Path(path).read_text())
    valid = (sample.get("evidence_type") == "fixture" and
             isinstance(sample.get("camera"), dict) and bool(sample["camera"].get("topic")) and
             bool(sample["camera"].get("sample")) and
             isinstance(sample.get("telemetry"), dict) and bool(sample["telemetry"].get("topic")) and
             bool(sample["telemetry"].get("sample")))
    print(f"{'PASS' if valid else 'FAIL'} FIXTURE schema: {path} (synthetic data; not live evidence)")
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--px4-dir", help="PX4-Autopilot checkout to check against environment.json")
    parser.add_argument("--live", action="store_true", help="require one received Gazebo camera and telemetry message")
    parser.add_argument("--camera-topic")
    parser.add_argument("--telemetry-topic")
    parser.add_argument("--fixture", help="validate a clearly labeled synthetic fixture instead of live messages")
    args = parser.parse_args()
    if args.fixture:
        return 0 if check_fixture(args.fixture) else 1
    checks = [check_python(), check_host(), check_gazebo(), check_px4(args.px4_dir)]
    if args.live:
        checks.append(check_live(args.camera_topic, args.telemetry_topic))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
