"""Build and verify only the scenario seeds declared by the repository."""
import hashlib
import json
from pathlib import Path
import shutil
import argparse

from scripts.build_scene import MANIFEST
from scripts.scenario_preset import LAYOUT, build

DECLARATION = Path(__file__).resolve().parents[1] / 'scene/manifests/courtyard-presets.json'
FILES = ('scene.json', 'scene.sdf', 'browser-scene.json', 'preset-report.json')


def declared_seeds(path=DECLARATION):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    seeds = data.get('seeds') if data.get('schema_version') == 1 and data.get('layout') == LAYOUT else None
    if (not isinstance(seeds, list) or not seeds or
            any(type(seed) is not int or not 0 <= seed <= 0xffffffff for seed in seeds) or
            len(set(seeds)) != len(seeds)):
        raise ValueError('preset declaration must contain unique unsigned 32-bit seeds and the supported layout')
    return seeds


def verify_preset_directory(folder, seed, source_bytes):
    folder = Path(folder)
    if {item.name for item in folder.iterdir()} != set(FILES):
        raise ValueError(f'seed {seed}: unexpected or missing generated artifacts')
    report = json.loads((folder / 'preset-report.json').read_text(encoding='utf-8'))
    if report.get('seed') != seed or report.get('layout') != LAYOUT:
        raise ValueError(f'seed {seed}: report does not match declaration')
    if hashlib.sha256(source_bytes).hexdigest() != report.get('source_manifest_sha256'):
        raise ValueError(f'seed {seed}: source manifest mismatch')
    for name in FILES[:-1]:
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != report.get('scene_sha256', {}).get(name):
            raise ValueError(f'seed {seed}: generated artifact mismatch: {name}')
    identity = {key: report[key] for key in ('schema_version', 'generator_version', 'layout',
               'seed', 'source_manifest_sha256', 'variation', 'scene_sha256')}
    canonical = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()
    if hashlib.sha256(canonical).hexdigest() != report.get('identity_sha256'):
        raise ValueError(f'seed {seed}: identity mismatch')


def build_declared(output, declaration=DECLARATION, source=MANIFEST):
    output = Path(output)
    seeds = declared_seeds(declaration)
    source_bytes = Path(source).read_bytes()
    staging = output.with_name(output.name + '.staging')
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        for seed in seeds:
            generated, report = build(source_bytes, LAYOUT, seed)
            folder = staging / str(seed)
            folder.mkdir()
            for name, content in generated.items():
                (folder / name).write_bytes(content)
            (folder / 'preset-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
            verify_preset_directory(folder, seed, source_bytes)
        (staging / 'index.json').write_text(json.dumps({'schema_version': 1, 'layout': LAYOUT,
            'seeds': seeds}, indent=2) + '\n', encoding='utf-8')
        if output.exists():
            shutil.rmtree(output)
        staging.rename(output)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return seeds


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print('Built declared scenario seeds: ' + ', '.join(map(str, build_declared(args.output))))
