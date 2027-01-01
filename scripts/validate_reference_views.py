#!/usr/bin/env python3
"""Validate the authored reference camera specifications, not rendered images."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/reference-views.json'
SCENE = ROOT / 'scene/manifests/courtyard.json'
REQUIRED = {'establishing', 'low_approach', 'facade', 'downward_pad', 'shadowed'}


def vector(value):
    return (isinstance(value, list) and len(value) == 3 and
            all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in value))


def validate(manifest, scene):
    errors = []
    def check(condition, message):
        if not condition:
            errors.append(message)
    check(manifest.get('schema_version') == 1, 'unsupported schema version')
    check(manifest.get('scene_manifest') == 'scene/manifests/courtyard.json', 'unexpected scene manifest path')
    check(manifest.get('scene_id') == scene.get('scene_id'), 'scene ID mismatch')
    check(manifest.get('frame') == scene.get('frame') and manifest.get('units') == scene.get('units'), 'scene frame or units mismatch')
    settings = manifest.get('renderer_settings', {})
    check(settings.get('projection') == 'perspective', 'projection must be perspective')
    for key in ('width_px', 'height_px'):
        value = settings.get(key)
        check(type(value) is int and value > 0, f'{key} must be a positive integer')
    def finite_number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    fov, near, far = (settings.get(k) for k in ('vertical_fov_deg', 'near_clip_m', 'far_clip_m'))
    check(finite_number(fov) and 0 < fov < 180, 'invalid vertical field of view')
    check(finite_number(near) and finite_number(far) and 0 < near < far, 'invalid clipping planes')
    for key in ('lighting', 'exposure', 'shadows', 'color_output'):
        check(isinstance(settings.get(key), str) and bool(settings[key].strip()), f'missing {key} setting')
    scene_views = scene.get('views', [])
    scene_ids = [v.get('id') for v in scene_views]
    check(len(scene_ids) == len(set(scene_ids)), 'duplicate scene view ID')
    refs = manifest.get('views', [])
    ids = [v.get('view_id') for v in refs]
    check(len(ids) == len(set(ids)), 'duplicate reference view ID')
    check(set(ids) == REQUIRED, 'reference views must contain exactly the five required IDs')
    for ref in refs:
        name = ref.get('view_id')
        matches = [v for v in scene_views if v.get('id') == name]
        check(len(matches) == 1, f'{name}: reference must resolve to exactly one scene view')
        check(isinstance(ref.get('purpose'), str) and bool(ref['purpose'].strip()), f'{name}: missing purpose')
        up = ref.get('up_world')
        check(vector(up), f'{name}: invalid up vector')
        if len(matches) != 1:
            continue
        eye, target = matches[0].get('eye_m'), matches[0].get('target_m')
        check(vector(eye) and vector(target), f'{name}: invalid eye or target')
        if not (vector(eye) and vector(target) and vector(up)):
            continue
        direction = [b - a for a, b in zip(eye, target)]
        cross = [direction[1]*up[2]-direction[2]*up[1], direction[2]*up[0]-direction[0]*up[2], direction[0]*up[1]-direction[1]*up[0]]
        check(sum(x*x for x in direction) > 1e-12, f'{name}: eye and target coincide')
        check(sum(x*x for x in cross) > 1e-12, f'{name}: up vector is zero or parallel to viewing direction')
    return errors


def main():
    try:
        manifest, scene = (json.loads(p.read_text()) for p in (MANIFEST, SCENE))
        errors = validate(manifest, scene)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f'Reference view validation failed: {exc}')
        return 1
    if errors:
        for error in errors:
            print(f'ERROR: {error}')
        return 1
    print('Validated five reference view specifications; rendered output not checked.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
