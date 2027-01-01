#!/usr/bin/env python3
"""Validate the repository's version 1 procedural-box scene and generated SDF."""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def vector(value, length=3):
    return isinstance(value, list) and len(value) == length and all(type(x) in (int, float) and math.isfinite(x) for x in value)


def validate(data, root):
    errors, warnings = [], []
    def error(where, message): errors.append(f'{where}: {message}')
    if not isinstance(data, dict):
        return ['manifest: expected an object'], warnings
    if data.get('schema_version') != 1: error('schema_version', 'expected version 1')
    if data.get('units') != 'm': error('units', 'expected m; convert dimensions and positions to metres')
    assets = data.get('assets')
    objects = data.get('objects')
    views = data.get('views')
    if not isinstance(assets, list) or not isinstance(objects, list) or not isinstance(views, list):
        return errors + ['manifest: assets, objects and views must be arrays'], warnings
    asset_ids = set()
    sdf_paths = []
    for asset in assets:
        if not isinstance(asset, dict) or not isinstance(asset.get('id'), str):
            error('assets', 'each asset needs a string id'); continue
        aid = asset['id']
        if aid in asset_ids: error(aid, 'duplicate asset id')
        asset_ids.add(aid)
        outputs = asset.get('outputs')
        if not isinstance(outputs, list) or not outputs: error(aid, 'declare output paths'); continue
        for path in outputs:
            if not isinstance(path, str) or not path or Path(path).is_absolute() or not (root / path).resolve().is_relative_to(root.resolve()):
                error(aid, f'invalid repository-relative output path {path!r}'); continue
            if not (root / path).is_file(): error(aid, f'missing asset output {path}; build or restore it')
            if path.endswith('.sdf'): sdf_paths.append(path)
    bounds = data.get('bounds_m', {})
    lo, hi = (bounds.get('min'), bounds.get('max')) if isinstance(bounds, dict) else (None, None)
    valid_bounds = vector(lo) and vector(hi) and all(a < b for a, b in zip(lo, hi))
    if not valid_bounds: error('bounds_m', 'expected ordered finite min/max vectors in metres')
    by_id = {}
    for obj in objects:
        if not isinstance(obj, dict) or not isinstance(obj.get('id'), str): error('objects', 'each object needs a string id'); continue
        name = obj['id']
        if name in by_id: error(name, 'duplicate object id')
        by_id[name] = obj
        center, size = obj.get('center_m'), obj.get('size_m')
        if not vector(center) or not vector(size) or any(x <= 0 for x in size):
            error(name, 'center_m and positive size_m must be finite 3-vectors in metres'); continue
        if valid_bounds and any(c-s/2 < a-1e-9 or c+s/2 > b+1e-9 for c,s,a,b in zip(center,size,lo,hi)):
            error(name, 'box exceeds scene bounds_m; check scale and position')
        collision = obj.get('collision')
        if type(collision) is not bool: error(name, 'collision must be boolean'); continue
        if not isinstance(obj.get('asset'), str) or obj.get('asset') not in asset_ids or obj.get('visual_ref') != obj.get('asset'):
            error(name, 'asset/visual_ref must reference a declared asset')
        if obj.get('collision_ref') != (obj.get('asset') if collision else None) or obj.get('collision_role') != ('obstacle' if collision else 'decorative_only'):
            error(name, 'collision_ref and collision_role must agree with collision flag')
    for path in dict.fromkeys(sdf_paths):
        try: models = ET.parse(root / path).getroot().findall('./world/model')
        except (OSError, ET.ParseError) as exc: error(path, f'cannot read SDF: {exc}'); continue
        names = [m.get('name') for m in models]
        if any(not name for name in names):
            error(path, 'SDF model missing a name; inspect or regenerate SDF')
            continue
        if len(names) != len(set(names)): error(path, 'duplicate SDF model names')
        mapped = {m.get('name'): m for m in models}
        sensor = data.get('gazebo_sensor', {})
        sensor_id = sensor.get('id')
        box_models = {name: model for name, model in mapped.items() if name != sensor_id}
        for name in sorted(set(by_id) | set(box_models)):
            if name not in by_id or name not in box_models: error(f'{path}:{name}', 'model missing from manifest or SDF; regenerate scene'); continue
            obj, model = by_id[name], box_models[name]
            try:
                pose = [float(x) for x in model.findtext('pose', '').split()]
                visual = [float(x) for x in model.findtext('./link/visual/geometry/box/size', '').split()]
                colliders = model.findall('./link/collision')
                if (len(pose) != 6 or pose[3:] != [0, 0, 0] or
                    model.find('pose').attrib or model.find('./link/pose') is not None or
                    model.find('./link/visual/pose') is not None or len(model.findall('./link')) != 1 or
                    len(model.findall('./link/visual')) != 1): raise ValueError('unsupported pose or model structure')
                if (len(visual) != 3 or len(obj.get('center_m', [])) != 3 or len(obj.get('size_m', [])) != 3 or
                    any(abs(a-b) > 5.1e-10 for a, b in zip(pose[:3], obj['center_m'])) or
                    any(abs(a-b) > 5.1e-10 for a, b in zip(visual, obj['size_m']))):
                    raise ValueError('visual bounds differ from manifest')
                if len(colliders) != int(obj.get('collision') is True): raise ValueError('collision count differs from manifest')
                if colliders:
                    collider = colliders[0]
                    size = [float(x) for x in collider.findtext('./geometry/box/size', '').split()]
                    if collider.find('pose') is not None or any(abs(a-b) > 1e-12 for a, b in zip(size, visual)): raise ValueError('collision bounds differ from visual box')
            except (ValueError, TypeError) as exc: error(f'{path}:{name}', f'{exc}; inspect or regenerate SDF')
        if sensor_id:
            camera = mapped.get(sensor_id)
            actual = camera.find('./link/sensor') if camera is not None else None
            if actual is None or actual.get('type') != 'camera' or actual.findtext('topic') != sensor.get('topic'):
                error(f'{path}:{sensor_id}', 'validation camera or declared topic missing; regenerate scene')
    if not sdf_paths: warnings.append('assets: no SDF output declared; generated collision bounds were not checked')
    for view in views:
        if not isinstance(view, dict): error('views', 'each view must be an object'); continue
        name = view.get('id', '<unnamed view>')
        eye, target, clip = view.get('eye_m'), view.get('target_m'), view.get('clip_m')
        if not vector(eye) or not vector(target): error(name, 'eye_m and target_m must be finite 3-vectors'); continue
        distance = math.dist(eye, target)
        if distance == 0: error(name, 'eye and target coincide'); continue
        if clip is None: warnings.append(f'{name}: clip_m is absent; camera clipping was not checked'); continue
        if not vector(clip, 2) or not 0 < clip[0] < clip[1]: error(name, 'clip_m must be [near, far] with 0 < near < far in metres'); continue
        if not clip[0] < distance < clip[1]: error(name, f'target depth {distance:.3f} m is outside clip_m {clip}; adjust clipping or view')
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', nargs='?', type=Path, default=ROOT / 'scene/manifests/courtyard.json')
    parser.add_argument('--root', type=Path, default=ROOT, help='repository root for asset output paths')
    args = parser.parse_args()
    try: data = json.loads(args.manifest.read_text())
    except (OSError, ValueError) as exc:
        print(f'ERROR manifest: {exc}'); return 1
    errors, warnings = validate(data, args.root)
    for item in errors: print('ERROR', item)
    for item in warnings: print('WARNING', item)
    print(f'{len(errors)} error(s), {len(warnings)} warning(s)')
    return int(bool(errors))


if __name__ == '__main__': raise SystemExit(main())
