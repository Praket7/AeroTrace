"""Read a populated Gazebo Pose_V sample without assuming its clock is aligned."""
import json
import math
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class GazeboPose:
    topic: str
    name: str
    position_m: tuple[float, float, float]
    orientation_xyzw: tuple[float, float, float, float]
    source_time_ns: int
    source_clock: str
    arrival_utc: str
    provenance: str


@dataclass(frozen=True)
class PoseResult:
    status: str
    poses: tuple[GazeboPose, ...] = ()
    reason: str | None = None


def parse_pose_vector(message, *, topic, arrival_utc, provenance="gazebo_transport"):
    if not isinstance(topic, str) or not topic.startswith("/"):
        raise ValueError("topic must be absolute")
    if provenance not in ("gazebo_transport", "synthetic_fixture"):
        raise ValueError("invalid provenance")
    try:
        parsed = datetime.fromisoformat(arrival_utc.replace("Z", "+00:00"))
        if not arrival_utc.endswith("Z") or parsed.utcoffset().total_seconds() != 0:
            raise ValueError
    except (AttributeError, TypeError, ValueError):
        raise ValueError("invalid UTC arrival timestamp") from None
    header = message.get("header") if isinstance(message, dict) else None
    stamp = header.get("stamp") if isinstance(header, dict) else None
    if not isinstance(stamp, dict):
        raise ValueError("missing Pose_V source timestamp")
    sec, nsec = stamp.get("sec", 0), stamp.get("nsec", 0)
    if isinstance(sec, str) and re.fullmatch(r"0|[1-9][0-9]*", sec):
        sec = int(sec)
    if type(sec) is not int or sec < 0 or type(nsec) is not int or not 0 <= nsec < 1_000_000_000:
        raise ValueError("invalid Pose_V source timestamp")
    entries = message.get("pose")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Pose_V contains no pose entries")
    result = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or not entry["name"].strip():
            raise ValueError("pose entry is missing a name")
        position, orientation = entry.get("position"), entry.get("orientation")
        if not isinstance(position, dict) or not isinstance(orientation, dict):
            raise ValueError("pose entry is missing position or orientation")
        p = tuple(position.get(k) for k in "xyz")
        q = tuple(orientation.get(k) for k in "xyzw")
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in p + q):
            raise ValueError("pose contains non-finite components")
        if not math.isclose(sum(v * v for v in q), 1.0, rel_tol=0, abs_tol=1e-2):
            raise ValueError("pose orientation is not a unit quaternion")
        result.append(GazeboPose(topic, entry["name"], p, q, sec * 1_000_000_000 + nsec,
                                 "gazebo_pose_vector_header_unaligned", arrival_utc, provenance))
    return tuple(result)


def read_once(topic, timeout_s=5):
    """Receive one advertised gz.msgs.Pose_V; empty vectors are unavailable."""
    if not isinstance(topic, str) or not topic.startswith("/") or any(c.isspace() for c in topic):
        return PoseResult("unavailable", reason="invalid absolute Gazebo topic")
    if type(timeout_s) not in (int, float) or not 0 < timeout_s <= 60:
        return PoseResult("unavailable", reason="timeout must be between 0 and 60 seconds")
    try:
        info = subprocess.run(["gz", "topic", "-i", "-t", topic], capture_output=True, text=True, timeout=timeout_s)
        section = info.stdout.split("Publishers [Address, Message Type]:", 1)
        section = section[1].split("Subscribers [Address, Message Type]:", 1)[0] if len(section) == 2 else ""
        types = re.findall(r"^\s*\S+,\s*(\S+)\s*$", section, re.MULTILINE)
        if info.returncode or not types or set(types) != {"gz.msgs.Pose_V"}:
            return PoseResult("unavailable", reason="no supported gz.msgs.Pose_V publisher")
        sample = subprocess.run(["gz", "topic", "-e", "-t", topic, "-n", "1", "--json-output"],
                                capture_output=True, text=True, timeout=timeout_s)
        if sample.returncode:
            return PoseResult("unavailable", reason="Gazebo pose receive failed")
        arrival = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        return PoseResult("available", parse_pose_vector(json.loads(sample.stdout), topic=topic, arrival_utc=arrival))
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return PoseResult("unavailable", reason=f"Gazebo transport unavailable: {type(exc).__name__}")
    except (ValueError, TypeError):
        return PoseResult("unavailable", reason="malformed or empty Gazebo pose vector")
