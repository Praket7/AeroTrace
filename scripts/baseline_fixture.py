#!/usr/bin/env python3
"""Run a hand-authored image sequence through the classical baseline, without flight."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.gazebo_camera import CameraFrame
from aerotrace.marker_detector import Detection, detect_marker
from aerotrace.visual_correction import visual_correction


def frame(shift, offset_ns):
    width, height = 120, 100
    pixels = bytearray([40] * (width * height))
    def rect(x0, y0, x1, y1):
        for y in range(y0, y1):
            for x in range(x0 + shift, x1 + shift):
                pixels[y * width + x] = 230
    if shift is not None:
        for bounds in ((25, 20, 85, 23), (25, 77, 85, 80),
                       (25, 23, 28, 77), (82, 23, 85, 77), (52, 27, 58, 40)):
            rect(*bounds)
    return CameraFrame('/fixture/camera', width, height, width, 'mono8', bytes(pixels),
                       offset_ns, 'fixture_offset', '2027-01-01T00:00:00Z', 'synthetic_fixture')


def run():
    samples = []
    for offset_ns, shift in ((0, 15), (1_000_000_000, 8), (2_000_000_000, 5), (3_000_000_000, None)):
        sample = frame(shift, offset_ns)
        detection = detect_marker(sample)
        proposal = visual_correction(sample)
        samples.append({'fixture_offset_ns': offset_ns,
                        'marker_center_px': list(detection.center_px) if isinstance(detection, Detection) else None,
                        'status': proposal.status, 'forward_m_s': proposal.forward_m_s, 'right_m_s': proposal.right_m_s})
    return {'kind': 'hand_authored_synthetic_open_loop_fixture',
            'outcome': 'mission_not_evaluated_no_vehicle_or_position', 'samples': samples}


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
