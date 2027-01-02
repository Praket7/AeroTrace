"""Build and verify only the scenario seeds declared by the repository."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

# Direct script execution puts scripts/ on sys.path, not the repository root.
# Resolve imports from this file so the documented CLI also works from elsewhere.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_scene import MANIFEST
from scripts.scenario_preset import LAYOUT, build

DECLARATION = Path(__file__).resolve().parents[1] / 'scene/manifests/courtyard-presets.json'
FILES = ('scene.json', 'scene.sdf', 'browser-scene.json', 'preset-report.json')
OWNER_FILE = '.aerotrace-declared-presets.json'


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
    requested_output = Path(output).absolute()
    if '..' in requested_output.parts:
        raise ValueError('output path must not contain traversal components')
    if requested_output.is_symlink():
        raise ValueError('refusing symlink output destination')
    for component in requested_output.parents:
        if component.is_symlink() and not (
                str(component) == '/var' and str(component.resolve()) == '/private/var'):
            raise ValueError(f'refusing symlink in output path: {component}')
    output = requested_output.parent.resolve() / requested_output.name
    if output == Path(output.anchor) or output == Path.cwd().absolute():
        raise ValueError('refusing unsafe preset output destination')
    seeds = declared_seeds(declaration)
    source_bytes = Path(source).read_bytes()
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name(output.name + '.lock')
    try:
        lock_fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError('another preset build is using this destination') from exc
    staging = None
    backup = None
    try:
        staging = Path(tempfile.mkdtemp(prefix=f'.{output.name}.staging-', dir=output.parent))
        if output.is_symlink():
            raise ValueError('refusing symlink output destination')
        if output.exists():
            marker = output / OWNER_FILE
            if not output.is_dir() or marker.is_symlink() or not marker.is_file():
                raise ValueError('refusing to replace an existing unowned preset output')
            try:
                owner = json.loads((output / OWNER_FILE).read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError('existing preset output has an invalid ownership marker') from exc
            if owner != {'schema_version': 1, 'builder': 'aerotrace-declared-presets'}:
                raise ValueError('existing preset output has an invalid ownership marker')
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
        (staging / OWNER_FILE).write_text(json.dumps({'schema_version': 1,
            'builder': 'aerotrace-declared-presets'}) + '\n', encoding='utf-8')
        if output.exists():
            backup = Path(tempfile.mkdtemp(prefix=f'.{output.name}.backup-', dir=output.parent))
            backup.rmdir()
            output.rename(backup)
        staging.rename(output)
        if backup is not None:
            shutil.rmtree(backup)
    except BaseException:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
        if backup is not None and backup.exists() and not output.exists():
            backup.rename(output)
        raise
    finally:
        os.close(lock_fd)
        lock.unlink(missing_ok=True)
    return seeds


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print('Built declared scenario seeds: ' + ', '.join(map(str, build_declared(args.output))))
