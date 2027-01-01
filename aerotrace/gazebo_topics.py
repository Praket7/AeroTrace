"""Gazebo Transport topic discovery and opt-in one-message probes."""
import json
import math
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone

from aerotrace.gazebo_camera import parse_image
from aerotrace.schema import ValidationError

_TOPIC = re.compile(r"^/[A-Za-z0-9_/.-]+$")
_SUPPORTED = {"gz.msgs.Image", "gz.msgs.Odometry"}


@dataclass(frozen=True)
class Topic:
    name: str
    message_types: tuple[str, ...]
    status: str


def parse_listing(output):
    """Return unique well-formed absolute names; raise on malformed/duplicate lines."""
    if not isinstance(output, str) or not output.strip():
        raise ValidationError("Gazebo returned an empty topic listing")
    names = []
    seen = set()
    for raw in output.splitlines():
        name = raw.strip()
        if not _TOPIC.fullmatch(name):
            raise ValidationError(f"malformed Gazebo topic name: {name!r}")
        if name in seen:
            raise ValidationError(f"duplicate Gazebo topic: {name}")
        seen.add(name)
        names.append(name)
    return tuple(names)


def parse_publishers(output):
    if not isinstance(output, str):
        raise ValidationError("invalid topic info output")
    marker = "Publishers [Address, Message Type]:"
    if output.count(marker) != 1:
        raise ValidationError("missing or duplicate publisher section")
    section = output.split(marker, 1)[1].split("Subscribers [Address, Message Type]:", 1)[0]
    types = []
    for line in section.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValidationError("malformed Gazebo publisher entry")
        types.append(parts[1])
    # Multiple publishers may legitimately advertise the same message type.
    return tuple(dict.fromkeys(types))


def validate_odometry(message):
    """Validate the position and unit quaternion needed for a pose probe."""
    pose = message.get("pose") if isinstance(message, dict) else None
    pose = pose.get("pose") if isinstance(pose, dict) else None
    if not isinstance(pose, dict):
        raise ValidationError("missing odometry pose")
    position, orientation = pose.get("position"), pose.get("orientation")
    if not isinstance(position, dict) or not isinstance(orientation, dict):
        raise ValidationError("missing odometry position/orientation")
    values = [position.get(k) for k in "xyz"] + [orientation.get(k) for k in "xyzw"]
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
        raise ValidationError("non-finite or missing odometry component")
    norm = sum(value * value for value in values[3:])
    if not math.isclose(norm, 1.0, rel_tol=0, abs_tol=1e-2):
        raise ValidationError("odometry orientation is not a unit quaternion")
    return message


def discover(timeout_s=5):
    """Discover locally visible names and publisher types; unsupported types remain visible."""
    if not isinstance(timeout_s, (int, float)) or isinstance(timeout_s, bool) or not 0 < timeout_s <= 60:
        raise ValidationError("timeout must be between 0 and 60 seconds")
    listing = subprocess.run(["gz", "topic", "-l"], capture_output=True, text=True, timeout=timeout_s)
    if listing.returncode:
        raise ValidationError("gz topic -l failed")
    names = parse_listing(listing.stdout)
    found = []
    for name in names:
        result = subprocess.run(["gz", "topic", "-i", "-t", name], capture_output=True,
                                text=True, timeout=timeout_s)
        if result.returncode:
            found.append(Topic(name, (), "info_unavailable"))
            continue
        try:
            types = parse_publishers(result.stdout)
        except ValidationError:
            found.append(Topic(name, (), "malformed_info"))
            continue
        status = "supported" if len(types) == 1 and types[0] in _SUPPORTED else "unsupported_or_ambiguous"
        found.append(Topic(name, types, status))
    return tuple(found)


def probe(camera_topic, pose_topic, timeout_s=5):
    """Opt-in validation of one camera frame and one Odometry payload."""
    for topic in (camera_topic, pose_topic):
        if not isinstance(topic, str) or not _TOPIC.fullmatch(topic):
            raise ValidationError("topics must be well-formed absolute Gazebo names")
    if camera_topic == pose_topic:
        raise ValidationError("camera and pose topics must be distinct")
    topics = {item.name: item for item in discover(timeout_s)}
    expected = ((camera_topic, "gz.msgs.Image"), (pose_topic, "gz.msgs.Odometry"))
    for name, message_type in expected:
        item = topics.get(name)
        if item is None:
            raise ValidationError(f"topic is not advertised: {name}")
        if item.message_types != (message_type,):
            raise ValidationError(f"{name} expected {message_type}; got {item.message_types or 'no publisher'}")
    results = []
    for name, message_type in expected:
        sample = subprocess.run(["gz", "topic", "-e", "-t", name, "-n", "1", "--json-output"],
                                capture_output=True, text=True, timeout=timeout_s)
        if sample.returncode:
            raise ValidationError(f"sample receive failed for {name}")
        try:
            message = json.loads(sample.stdout)
        except (ValueError, TypeError):
            raise ValidationError(f"malformed JSON sample for {name}") from None
        if message_type == "gz.msgs.Image":
            arrival = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
            frame = parse_image(message, topic=name, arrival_utc=arrival, provenance="gazebo_transport")
            results.append({"topic": name, "message_type": message_type, "width_px": frame.width_px,
                            "height_px": frame.height_px, "encoding": frame.encoding})
        else:
            validate_odometry(message)
            results.append({"topic": name, "message_type": message_type, "pose_valid": True})
    return tuple(results)
