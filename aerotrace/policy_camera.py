"""Convert validated Gazebo camera frames to the local policy RGB8 contract."""
from dataclasses import dataclass
import hashlib


@dataclass(frozen=True)
class PolicyCameraInput:
    """Policy request plus calibration and source lineage kept alongside it."""
    request: dict
    calibration: dict
    lineage: dict


def to_policy_input(frame, calibration_import, *, sim_time_ns):
    """Convert packed/padded mono8, rgb8 or bgr8 frame bytes to packed RGB8.

    `sim_time_ns` must come from a trusted clock mapping. Gazebo header stamps
    are retained in lineage but are not presumed to be simulation time.
    """
    calibration = calibration_import.get('calibration') if isinstance(calibration_import, dict) else None
    digest = calibration_import.get('source_sha256') if isinstance(calibration_import, dict) else None
    if not isinstance(calibration, dict) or not isinstance(digest, str) or len(digest) != 64:
        raise ValueError('validated calibration import with source SHA-256 required')
    if type(sim_time_ns) is not int or sim_time_ns < 0:
        raise ValueError('mapped simulation time must be nonnegative integer nanoseconds')
    width, height = frame.width_px, frame.height_px
    if calibration.get('image') != {'width_px': width, 'height_px': height}:
        raise ValueError('calibration image dimensions must match captured frame')
    channels = {'mono8': 1, 'rgb8': 3, 'bgr8': 3}.get(frame.encoding)
    if channels is None or frame.step_bytes < width * channels or len(frame.data) != frame.step_bytes * height:
        raise ValueError('unsupported or malformed captured frame')
    packed = bytearray(width * height * 3)
    out = 0
    for row in range(height):
        start = row * frame.step_bytes
        for col in range(width):
            pos = start + col * channels
            if frame.encoding == 'mono8':
                value = frame.data[pos]
                packed[out:out + 3] = bytes((value, value, value))
            elif frame.encoding == 'rgb8':
                packed[out:out + 3] = frame.data[pos:pos + 3]
            else:
                packed[out:out + 3] = frame.data[pos:pos + 3][::-1]
            out += 3
    capture_id = frame.frame_id or hashlib.sha256(
        frame.topic.encode() + b'\0' + str(frame.source_time_ns).encode() + b'\0' + frame.data
    ).hexdigest()
    request = {'version': 1, 'frame': {'frame_id': capture_id, 'sim_time_ns': sim_time_ns,
                'encoding': 'rgb8', 'width_px': width, 'height_px': height, 'data': bytes(packed)}}
    lineage = {'capture_id': capture_id, 'topic': frame.topic,
               'source_time_ns': frame.source_time_ns, 'source_clock': frame.source_clock,
               'sim_time_ns': sim_time_ns, 'arrival_utc': frame.arrival_utc,
               'provenance': frame.provenance, 'source_encoding': frame.encoding,
               'policy_encoding': 'rgb8', 'calibration_sha256': digest,
               'camera_id': calibration['provenance']['camera_id']}
    return PolicyCameraInput(request, calibration, lineage)
