#!/usr/bin/env python3
"""Generate a versioned, seeded courtyard fixture and its content hashes."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

# Keep the CLI independent of the caller's working directory and PYTHONPATH.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_scene import MANIFEST, generate, generate_browser

LAYOUT = 'courtyard-props-v1'
GENERATOR_VERSION = 'scenario-preset-v1'
# Discrete, metre-valued offsets for one freestanding cabinet. Order is contractual.
OFFSETS_M = [-0.3, -0.1, 0.1, 0.3]


def create(base, layout, seed):
    if layout != LAYOUT:
        raise ValueError(f'unsupported layout: {layout}')
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError('seed must be an integer in [0, 4294967295]')
    data = copy.deepcopy(base)
    cabinet = next((o for o in data['objects'] if o['id'] == 'cabinet_3'), None)
    if cabinet is None or cabinet['center_m'] != [13, 8, 0.6]:
        raise ValueError('unsupported base layout: cabinet_3 differs from v1')
    # Hash the explicitly encoded seed rather than relying on a runtime PRNG version.
    choice = hashlib.sha256(f'{LAYOUT}:{seed}'.encode('ascii')).digest()[0] % len(OFFSETS_M)
    cabinet['center_m'][0] = round(13 + OFFSETS_M[choice], 1)
    data['_preset_variation'] = {'object_id': 'cabinet_3', 'axis': 'east',
                                 'offset_m': OFFSETS_M[choice]}
    return data


def build(base_bytes, layout, seed):
    data = create(json.loads(base_bytes), layout, seed)
    files = {
        'scene.json': (json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode('utf-8'),
        'scene.sdf': generate(data, ROOT / 'web/public/scenarios' / layout / str(seed) / 'scene.sdf').encode('utf-8'),
        'browser-scene.json': generate_browser(data).encode('utf-8'),
    }
    sha = lambda b: hashlib.sha256(b).hexdigest()
    report = {'schema_version': 1, 'generator_version': GENERATOR_VERSION,
              'layout': layout, 'seed': seed, 'source_manifest_sha256': sha(base_bytes),
              'variation': data['_preset_variation'],
              'scene_sha256': {name: sha(content) for name, content in files.items()}}
    identity = {key: report[key] for key in ('schema_version', 'generator_version', 'layout',
                                              'seed', 'source_manifest_sha256', 'variation', 'scene_sha256')}
    report['identity_sha256'] = sha(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode())
    return files, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layout', required=True)
    parser.add_argument('--seed', required=True, type=int)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    try:
        files, report = build(MANIFEST.read_bytes(), args.layout, args.seed)
    except ValueError as exc:
        parser.error(str(exc))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (args.output_dir / name).write_bytes(content)
    rendered = json.dumps(report, indent=2) + '\n'
    (args.output_dir / 'preset-report.json').write_text(rendered, encoding='utf-8')
    print(rendered, end='')


if __name__ == '__main__':
    main()
