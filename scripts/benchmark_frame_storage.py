"""Reproducible synthetic camera-write workload for the bounded recorder."""
import argparse
import json
import os
import platform
import tempfile
import time
import uuid

from aerotrace.gazebo_camera import CameraFrame
from aerotrace.live_recorder import LiveRecorder


def run(width, height, frames, capacity):
    if min(width, height, frames, capacity) < 1:
        raise ValueError('width, height, frames, and capacity must be positive')
    frame_bytes = width * height * 3
    payload = bytes(frame_bytes)
    manifest = {
        'schema_version': 1, 'run_id': 'frame-bench-' + uuid.uuid4().hex[:12],
        'code_revision': 'synthetic-benchmark',
        'versions': {'px4': 'not-used', 'gazebo': 'not-used'},
        'scene': {'revision': 'synthetic', 'sha256': '0' * 64, 'rendering_settings': 'not-used'},
        'policy': {'name': 'synthetic-benchmark', 'version': '1',
                   'disclosure': {'inputs': ['camera'], 'privileged_simulator_state': False}},
        'seeds': {'scenario': 0},
        'clock': {'simulation': 'synthetic nanoseconds', 'arrival': 'UTC', 'mapping': 'not applicable'},
        'created_utc': '2027-01-01T00:00:00Z'}
    with tempfile.TemporaryDirectory(prefix='aerotrace-frame-bench-') as root:
        recorder = LiveRecorder(root, manifest, '2027-01-01T00:00:00Z', capacity=capacity)
        frame = CameraFrame('/synthetic/camera', width, height, width * 3, 'rgb8', payload,
                            0, 'synthetic', '2027-01-01T00:00:00Z', 'synthetic_fixture', 'bench')
        started = time.perf_counter()
        for index in range(frames):
            recorder.record_camera(frame)
        recorder.close('2027-01-01T00:00:01Z')
        elapsed = time.perf_counter() - started
        accepted = frames - recorder.dropped
    return {
        'workload': {'frames_offered': frames, 'width_px': width, 'height_px': height,
                     'encoding': 'rgb8', 'bytes_per_frame': frame_bytes, 'queue_capacity_frames': capacity},
        'result': {'frames_written': accepted, 'frames_dropped': recorder.dropped,
                   'elapsed_seconds_including_drain_and_close': round(elapsed, 6),
                   'write_fps': round(accepted / elapsed, 3),
                   'payload_mib_per_second': round(accepted * frame_bytes / elapsed / (1024 * 1024), 3)},
        'hardware': {'platform': platform.platform(), 'machine': platform.machine(),
                     'processor': platform.processor() or 'unreported', 'logical_cpus': os.cpu_count()},
        'scope': 'synthetic zero-filled RGB8 payload; local filesystem; no simulator or camera'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width', type=int, default=640)
    parser.add_argument('--height', type=int, default=480)
    parser.add_argument('--frames', type=int, default=100)
    parser.add_argument('--capacity', type=int, default=8)
    args = parser.parse_args()
    print(json.dumps(run(args.width, args.height, args.frames, args.capacity), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
