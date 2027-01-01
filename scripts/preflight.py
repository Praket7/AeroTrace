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
    actual = f"{system} {version or 'unknown'} {arch}"
    if host_ok:
        print(f"PASS host: {actual}; matches documented macOS 15 Sequoia arm64 target")
    else:
        print(f"FAIL host: {actual}; profile requires macOS 15 Sequoia arm64 (Gazebo binary support is only documented for that target); use a supported host or treat this install as unqualified")
    return host_ok


def check_gazebo():
    code, output = run(["gz", "sim", "--versions"])
    version = re.search(r"(?:^|\n)(\d+\.\d+\.\d+)(?:\s|$)", output)
    ok = (code == 0 and version is not None and
          int(version[1].split(".")[0]) == MANIFEST["gazebo"]["gz_sim_major"])
    detected = version[1] if version else (output or "unavailable")
    print(f"{'PASS' if ok else 'FAIL'} Gazebo gz-sim: {detected}; expected Harmonic gz-sim "
          f"{MANIFEST['gazebo']['gz_sim_major']}.x (command: `gz sim --versions`)")
    if not ok:
        print("  Action: from the pinned PX4 checkout, install the simulator formula first "
              "(`brew tap PX4/px4 && brew install px4-sim`), then run "
              "`./Tools/setup/macos.sh --sim-tools` and rerun preflight")
    return ok


def check_build_tools():
    """Report the native tools installed by PX4's macOS setup helper."""
    tools = (("git", ["git", "--version"]), ("make", ["make", "--version"]),
             ("cmake", ["cmake", "--version"]), ("ninja", ["ninja", "--version"]),
             ("clang", ["clang", "--version"]))
    passed = True
    for name, command in tools:
        code, output = run(command)
        first_line = output.splitlines()[0] if output else "unavailable"
        found = code == 0
        print(f"{'PASS' if found else 'FAIL'} build tool {name}: {first_line} (command: `{ ' '.join(command) }`)")
        passed &= found
    if not passed:
        print("  Action: from the pinned PX4 checkout, install the simulator formula first (`brew tap PX4/px4 && brew install px4-sim`), then run `./Tools/setup/macos.sh --sim-tools`; verify the missing command(s) above")
    return passed


def check_px4(path):
    if not path:
        print("BLOCKED PX4 checkout: no checkout supplied; run `git clone --branch v1.16.0 --recurse-submodules https://github.com/PX4/PX4-Autopilot.git` and pass its path with --px4-dir")
        return False
    repo = Path(path).expanduser()
    code, revision = run(["git", "-C", str(repo), "describe", "--tags", "--exact-match"])
    if not (repo / "Makefile").is_file():
        print(f"BLOCKED PX4 checkout: Makefile not found at {repo}; provide a complete v1.16.0 checkout (see docs/compatibility.md#clean-setup)")
        return False
    code_commit, commit = run(["git", "-C", str(repo), "rev-parse", "HEAD"])
    code_target, _ = run(["make", "-C", str(repo), "-n",
                          MANIFEST["px4"]["sitl_target"],
                          MANIFEST["px4"]["camera_model_target"]])
    pinned = (code == 0 and revision.strip() == MANIFEST["px4"]["ref"] and
              code_commit == 0 and commit.startswith(MANIFEST["px4"]["commit"]))
    code_submodules, submodules = run(["git", "-C", str(repo), "submodule", "status", "--recursive"])
    bad_submodules = [line for line in submodules.splitlines() if line and line[0] != " "]
    submodules_ok = code_submodules == 0 and bool(submodules) and not bad_submodules
    target = code_target == 0
    tag = revision.strip() if code == 0 else "none (no exact tag)"
    print(f"{'PASS' if pinned else 'FAIL'} PX4 checkout: tag={tag}, HEAD={commit or 'unavailable'}; "
          f"expected {MANIFEST['px4']['ref']} at prefix {MANIFEST['px4']['commit']}")
    print(f"{'PASS' if submodules_ok else 'FAIL'} PX4 recursive submodules: {len(submodules.splitlines()) - len(bad_submodules) if code_submodules == 0 else 0} initialized, {len(bad_submodules)} missing/changed")
    if not submodules_ok:
        details = "; ".join(bad_submodules[:5])
        if details:
            print(f"  First unresolved entries: {details}")
        print(f"  Action: in this checkout run `git submodule update --init --recursive`; inspect `git -C {repo} submodule status --recursive` before retrying")
    targets = " ".join((MANIFEST["px4"]["sitl_target"],
                        MANIFEST["px4"]["camera_model_target"]))
    print(f"{'PASS' if target else 'FAIL'} PX4 camera SITL make targets: `{targets}` "
          f"{'available' if target else 'unavailable; verify this is a complete checkout with initialized submodules'}")
    if not pinned:
        print(f"  Action: use a clean v1.16.0 checkout: `git clone --branch {MANIFEST['px4']['ref']} --recurse-submodules {MANIFEST['px4']['repository']}`")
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
    checks = [check_python(), check_host(), check_build_tools(), check_gazebo(), check_px4(args.px4_dir)]
    if args.live:
        checks.append(check_live(args.camera_topic, args.telemetry_topic))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
