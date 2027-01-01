#!/usr/bin/env python3
"""Sample the planned observer path; output is pose data, not rendered frames."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sample(path):
    sampling, keys = path['sampling'], path['keyframes']
    fps, duration = sampling['fps'], sampling['duration_s']
    if not isinstance(fps, int) or isinstance(fps, bool) or fps <= 0 or not math.isfinite(duration) or duration <= 0 or not float(duration * fps).is_integer():
        raise ValueError('fps and duration must define a positive whole number of intervals')
    if len(keys) < 2 or keys[0]['time_s'] != 0 or keys[-1]['time_s'] != duration:
        raise ValueError('keyframes must span the duration')
    if any(not math.isfinite(k['time_s']) for k in keys) or any(a['time_s'] >= b['time_s'] for a, b in zip(keys, keys[1:])):
        raise ValueError('keyframe times must increase')
    for k in keys:
        for name in ('eye_m', 'target_m'):
            if len(k[name]) != 3 or any(not math.isfinite(v) for v in k[name]):
                raise ValueError('camera vectors must have three finite values')
    for i in range(int(duration * fps) + 1):
        t = i / fps
        a, b = next((a, b) for a, b in zip(keys, keys[1:]) if a['time_s'] <= t <= b['time_s'])
        f = (t - a['time_s']) / (b['time_s'] - a['time_s'])
        vectors = {name: [x + f * (y - x) for x, y in zip(a[name], b[name])] for name in ('eye_m', 'target_m')}
        if math.dist(vectors['eye_m'], vectors['target_m']) < 1e-9:
            raise ValueError('eye and target coincide')
        yield {'frame_index': i, 'path_time_s': t, **vectors}


if __name__ == '__main__':
    path = json.loads((ROOT / 'scene/motion/reference-path.json').read_text())
    print(json.dumps({'path': path, 'frames': list(sample(path))}, indent=2))
