#!/usr/bin/env python3
"""Capture one validated gz image JSON message to a new private file."""
import argparse
import json
import os
import select
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.gazebo_camera import _MAX_JSON_CHARS, _READ_CHUNK_CHARS, parse_image


def capture(topic, output, timeout_s):
    if not topic.startswith('/') or any(c.isspace() for c in topic):
        raise ValueError('topic must be an absolute Gazebo topic')
    process = subprocess.Popen(
        ['gz', 'topic', '-e', '-n', '1', '-t', topic, '--json-output'],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    raw = bytearray()
    deadline = time.monotonic() + timeout_s
    try:
        fd = process.stdout.fileno()
        while b'\n' not in raw:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], max(0, remaining))[0]:
                raise TimeoutError('timed out waiting for one JSON image message')
            chunk = os.read(fd, min(_READ_CHUNK_CHARS, _MAX_JSON_CHARS + 1 - len(raw)))
            if not chunk:
                raise RuntimeError(f'gz topic ended before an image message (exit {process.poll()})')
            raw.extend(chunk)
            if len(raw) > _MAX_JSON_CHARS:
                raise ValueError('serialized image message exceeds size limit')
        line = bytes(raw[:raw.index(b'\n') + 1])
        message = json.loads(line)
        arrival = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
        frame = parse_image(message, topic=topic, arrival_utc=arrival, provenance='gazebo_transport')
        fd_out = os.open(Path(output), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            offset = 0
            while offset < len(line):
                offset += os.write(fd_out, line[offset:])
        finally:
            os.close(fd_out)
        return {'status': 'captured', 'topic': topic, 'message_type': 'gz.msgs.Image',
                'width_px': frame.width_px, 'height_px': frame.height_px, 'encoding': frame.encoding,
                'source_time_ns': frame.source_time_ns, 'coordinate_frame_id': frame.coordinate_frame_id,
                'serialized_bytes': len(line), 'private_file': str(output), 'file_mode': '0600'}
    finally:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', required=True)
    parser.add_argument('--output', required=True, type=Path,
                        help='new private path; must not already exist')
    parser.add_argument('--timeout', type=float, default=10.0)
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 60:
        parser.error('--timeout must be between 0 and 60 seconds')
    try:
        report = capture(args.topic, args.output, args.timeout)
    except (OSError, RuntimeError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        parser.exit(2, f'camera capture failed: {type(exc).__name__}: {exc}\n')
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
