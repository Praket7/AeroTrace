#!/usr/bin/env python3
"""Pair rendered frame files with a deterministic camera path and measure timing."""
import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path

from scripts.motion_path import sample


def build_report(path, captures, output_dir):
    poses = list(sample(path))
    if not isinstance(captures, list) or not captures:
        raise ValueError('captures must be a non-empty list')
    output_dir = Path(output_dir)
    rows = []
    previous = None
    for index, capture in enumerate(captures):
        if capture.get('frame_index') != index or index >= len(poses):
            raise ValueError('capture frame_index values must be contiguous from zero and within path')
        timestamp = capture.get('capture_time_ns')
        if not isinstance(timestamp, int) or isinstance(timestamp, bool) or timestamp < 0 or (previous is not None and timestamp <= previous):
            raise ValueError('capture_time_ns must be non-negative and strictly increasing')
        source = Path(capture['image_path'])
        if not source.is_file():
            raise ValueError(f'missing frame image: {source}')
        raw = source.read_bytes()
        if not raw:
            raise ValueError(f'empty frame image: {source}')
        dest = output_dir / f'frame-{index:06d}{source.suffix.lower() or ".bin"}'
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        rows.append({**poses[index], 'capture_time_ns': timestamp,
                     'frame_file': dest.name, 'sha256': hashlib.sha256(raw).hexdigest()})
        previous = timestamp
    intervals = [b['capture_time_ns'] - a['capture_time_ns'] for a, b in zip(rows, rows[1:])]
    expected = 1_000_000_000 / path['sampling']['fps']
    return {
        'evidence_type': 'renderer frame files supplied by caller',
        'clock': 'capture_time_ns supplied by caller; clock domain not inferred',
        'frames': rows,
        'timing': {'interval_count': len(intervals), 'expected_interval_ns': expected,
                   'intervals_ns': intervals, 'min_interval_ns': min(intervals) if intervals else None,
                   'max_interval_ns': max(intervals) if intervals else None,
                   'irregular_intervals': [v for v in intervals if not math.isclose(v, expected, rel_tol=0.0, abs_tol=1)]},
        'effects': {'rolling_shutter': 'unsupported: readout timing not supplied',
                    'exposure': 'unsupported: exposure duration/settings not supplied'},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures_json', type=Path, help='JSON list with frame_index, capture_time_ns, image_path')
    parser.add_argument('--path', type=Path, default=Path('scene/motion/reference-path.json'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = build_report(json.loads(args.path.read_text()), json.loads(args.captures_json.read_text()), args.output)
    (args.output / 'motion-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'frames': len(report['frames']), 'timing': report['timing'], 'effects': report['effects']}, indent=2))


if __name__ == '__main__':
    main()
