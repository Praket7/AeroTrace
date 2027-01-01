#!/usr/bin/env python3
"""Validate the original-geometry manifest and generate a deterministic SDF world."""
import argparse
import copy
import json
import math
import html
import hashlib
import random
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/courtyard.json'
OUTPUT = ROOT / 'scene/worlds/courtyard.sdf'
BROWSER_OUTPUT = ROOT / 'web/public/scenes/courtyard.json'
LOW_SUN_OUTPUT = ROOT / 'scene/worlds/courtyard-low-sun.sdf'
LOW_SUN_BROWSER_OUTPUT = ROOT / 'web/public/scenes/courtyard-low-sun.json'
LOW_SUN_DIRECTION = [-0.5, 0.3, -0.15]
VARIANT_SCHEMA = 'courtyard-variation-v1'
VARIANT_OFFSET_BOUND_M = 0.25
CANONICAL_DECIMAL_PLACES = 9

def _canonicalize_numbers(value):
    """Round generated numeric values to a platform-independent nanounit grid."""
    if isinstance(value, float):
        rounded = round(value, CANONICAL_DECIMAL_PLACES)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, list):
        return [_canonicalize_numbers(item) for item in value]
    if isinstance(value, dict):
        return {key: _canonicalize_numbers(item) for key, item in value.items()}
    return value

def _format_number(value):
    return str(_canonicalize_numbers(value))

def asset_provenance_hash(data):
    """Hash canonical asset records, independent of JSON whitespace/order."""
    records = sorted(data['assets'], key=lambda item: item['id'])
    payload = json.dumps(records, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()

def _canonical_hash(value):
    payload = json.dumps(_canonicalize_numbers(value), sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()

def seeded_variant(data, seed):
    """Apply deterministic, bounded layout jitter to decorative objects only."""
    if type(seed) is not int or not -(2**63) <= seed < 2**63:
        raise ValueError('seed must be a signed 64-bit integer')
    variant = copy.deepcopy(data)
    rng = random.Random(f'{VARIANT_SCHEMA}:{seed}')
    changes = []
    fixed_ids = {region['id'] for region in variant.get('ground_regions', [])}
    for obj in variant['objects']:
        if obj['collision'] or obj['id'] in fixed_ids:
            continue
        offset = [round(rng.uniform(-VARIANT_OFFSET_BOUND_M, VARIANT_OFFSET_BOUND_M), 6)
                  for _ in range(2)] + [0.0]
        obj['center_m'] = [round(value + delta, 6)
                           for value, delta in zip(obj['center_m'], offset)]
        changes.append({'id': obj['id'], 'offset_m': offset})
    validate(variant)
    variation = {
        'schema': VARIANT_SCHEMA, 'seed': seed,
        'offset_bound_m': VARIANT_OFFSET_BOUND_M,
        'asset_provenance_sha256': asset_provenance_hash(data),
        'object_offsets': changes,
    }
    variant['variation'] = {**variation, 'scene_sha256': _canonical_hash({
        'scene': variant, 'variation': variation,
    })}
    return variant

def validate(data):
    if data['units'] != 'm' or data['frame'] != 'right-handed: +X east, +Y north, +Z up':
        raise ValueError('unsupported units or frame')
    def vector(value, length):
        return (isinstance(value, list) and len(value) == length and
                all(type(x) in (int, float) and math.isfinite(x) for x in value))

    if not vector(data.get('origin_m'), 3) or data['origin_m'] != [0, 0, 0]:
        raise ValueError('origin must be [0, 0, 0] in the declared frame')
    bounds = data.get('bounds_m')
    if (not isinstance(bounds, dict) or not vector(bounds.get('min'), 3)
            or not vector(bounds.get('max'), 3)
            or any(lo >= hi for lo, hi in zip(bounds['min'], bounds['max']))):
        raise ValueError('invalid world bounds')
    lighting = data['lighting']
    direction = lighting.get('direction_world_enu')
    gz = lighting['gazebo']
    if (lighting.get('preset') not in ('daylight-v1', 'low-sun-v1') or not vector(direction, 3)
            or direction[2] >= 0 or not any(direction)
            or not vector(gz.get('sun_pose_m_rpy'), 6)
            or any(not vector(gz.get(k), 4) or any(x < 0 or x > 1 for x in gz[k])
                   for k in ('ambient_rgba', 'background_rgba', 'sun_diffuse_rgba'))
            or gz.get('cast_shadows') is not True):
        raise ValueError('invalid lighting preset')
    assets = {a['id']: a for a in data['assets']}
    if len(assets) != len(data['assets']) or not assets:
        raise ValueError('duplicate or missing asset')
    for asset in assets.values():
        if asset['license'] != 'MIT' or asset['redistribution'] != 'permitted' or not asset['author'] or not asset['source']:
            raise ValueError('unapproved or incomplete provenance')
    ids = set()
    for obj in data['objects']:
        if not isinstance(obj['id'], str) or not obj['id'] or obj['id'] in ids or obj['asset'] not in assets:
            raise ValueError('duplicate object or unknown asset')
        ids.add(obj['id'])
        if 'collision_ref' not in obj or obj.get('visual_ref') != obj['asset'] or obj.get('collision_ref') != (obj['asset'] if obj.get('collision') is True else None):
            raise ValueError('invalid visual or collision reference')
        for key, length in [('center_m', 3), ('size_m', 3), ('color', 4)]:
            values = obj[key]
            if len(values) != length or any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
                raise ValueError('invalid ' + key)
        if any(x <= 0 for x in obj['size_m']) or any(x < 0 or x > 1 for x in obj['color']) or type(obj['collision']) is not bool:
            raise ValueError('invalid box attributes')
        if obj.get('collision_role') != ('obstacle' if obj['collision'] else 'decorative_only'):
            raise ValueError('collision role disagrees with collision flag: ' + obj['id'])
        if any(center - size / 2 < lo - 1e-12 or center + size / 2 > hi + 1e-12
               for center, size, lo, hi in zip(obj['center_m'], obj['size_m'], bounds['min'], bounds['max'])):
            raise ValueError('object outside world bounds: ' + obj['id'])
    objects = {obj['id']: obj for obj in data['objects']}
    required = {'wall_n20', 'wall_20', 'wall_south', 'wall_north',
                'cabinet_0', 'cabinet_1', 'cabinet_2', 'cabinet_3',
                'bollard_0', 'bollard_1'}
    if data['scene_id'] == 'industrial-courtyard-v1' and any(name not in objects or objects[name]['collision_role'] != 'obstacle' for name in required):
        raise ValueError('missing boundary or prop obstacle')
    fixture = data.get('clearance_fixture', {})
    lo, hi = fixture.get('min_m'), fixture.get('max_m')
    if (not vector(lo, 3) or not vector(hi, 3)
            or any(a >= b or a < wlo or b > whi for a, b, wlo, whi in
                   zip(lo, hi, bounds['min'], bounds['max']))):
        raise ValueError('invalid clearance fixture')
    for obj in data['objects']:
        if all(c + s / 2 >= a and c - s / 2 <= b for c, s, a, b in
               zip(obj['center_m'], obj['size_m'], lo, hi)):
            raise ValueError('clearance fixture intersects ' + obj['id'])
    regions = data.get('ground_regions', [])
    if data['scene_id'] == 'industrial-courtyard-v1' and ({r.get('material') for r in regions} != {'concrete', 'asphalt', 'gravel'} or len(regions) != 3):
        raise ValueError('three distinct ground materials required')
    sensor = data.get('gazebo_sensor', {})
    if (not isinstance(sensor.get('id'), str) or not sensor['id']
            or not vector(sensor.get('pose_m_rpy'), 6)
            or not isinstance(sensor.get('topic'), str) or not sensor['topic'].startswith('/')
            or type(sensor.get('update_rate_hz')) not in (int, float) or sensor['update_rate_hz'] <= 0
            or type(sensor.get('width_px')) is not int or sensor['width_px'] <= 0
            or type(sensor.get('height_px')) is not int or sensor['height_px'] <= 0
            or type(sensor.get('horizontal_fov_rad')) not in (int, float)
            or not 0 < sensor['horizontal_fov_rad'] < math.pi
            or type(sensor.get('near_clip_m')) not in (int, float)
            or type(sensor.get('far_clip_m')) not in (int, float)
            or not 0 < sensor['near_clip_m'] < sensor['far_clip_m']):
        raise ValueError('invalid Gazebo validation camera')
    for region in regions:
        obj = objects.get(region.get('id'))
        xy = region.get('bounds_xy_m')
        scale = region.get('detail_scale_m')
        if (obj is None or obj['collision'] or not vector(xy, 4)
                or type(scale) not in (int, float) or not math.isfinite(scale) or scale <= 0):
            raise ValueError('invalid ground region')
        actual = [obj['center_m'][0] - obj['size_m'][0] / 2,
                  obj['center_m'][1] - obj['size_m'][1] / 2,
                  obj['center_m'][0] + obj['size_m'][0] / 2,
                  obj['center_m'][1] + obj['size_m'][1] / 2]
        if any(abs(a - b) > 1e-9 for a, b in zip(actual, xy)):
            raise ValueError('ground region bounds mismatch: ' + region['id'])
    if len({v['id'] for v in data['views']}) != 5:
        raise ValueError('five unique views required')
    for view in data['views']:
        for key in ('eye_m', 'target_m'):
            if len(view[key]) != 3 or any(not math.isfinite(x) for x in view[key]):
                raise ValueError('invalid view')
        if view['eye_m'] == view['target_m']:
            raise ValueError('zero view direction')

def low_sun_variant(data):
    """Copy the baseline, changing only the labeled light direction."""
    variant = copy.deepcopy(data)
    variant['lighting']['preset'] = 'low-sun-v1'
    variant['lighting']['direction_world_enu'] = LOW_SUN_DIRECTION.copy()
    return variant

def generate(data):
    validate(data)
    sdf = ET.Element('sdf', version='1.8')
    world = ET.SubElement(sdf, 'world', name=data['scene_id'])
    scene = ET.SubElement(world, 'scene')
    lighting = data['lighting']
    gz = lighting['gazebo']
    values = lambda v: ' '.join(map(_format_number, v))
    ET.SubElement(scene, 'ambient').text = values(gz['ambient_rgba'])
    ET.SubElement(scene, 'background').text = values(gz['background_rgba'])
    light = ET.SubElement(world, 'light', name='sun', type='directional')
    ET.SubElement(light, 'pose').text = values(gz['sun_pose_m_rpy'])
    ET.SubElement(light, 'diffuse').text = values(gz['sun_diffuse_rgba'])
    ET.SubElement(light, 'direction').text = values(lighting['direction_world_enu'])
    ET.SubElement(light, 'cast_shadows').text = str(gz['cast_shadows']).lower()
    for filename, name in (
            ('gz-sim-physics-system', 'gz::sim::systems::Physics'),
            ('gz-sim-user-commands-system', 'gz::sim::systems::UserCommands'),
            ('gz-sim-scene-broadcaster-system', 'gz::sim::systems::SceneBroadcaster')):
        ET.SubElement(world, 'plugin', filename=filename, name=name)
    sensors_plugin = ET.SubElement(world, 'plugin', filename='gz-sim-sensors-system',
                                   name='gz::sim::systems::Sensors')
    ET.SubElement(sensors_plugin, 'render_engine').text = 'ogre2'
    camera = data['gazebo_sensor']
    rig = ET.SubElement(world, 'model', name=camera['id'])
    ET.SubElement(rig, 'static').text = 'true'
    link = ET.SubElement(rig, 'link', name='camera_link')
    sensor = ET.SubElement(link, 'sensor', name='camera', type='camera')
    ET.SubElement(sensor, 'pose').text = values(camera['pose_m_rpy'])
    ET.SubElement(sensor, 'always_on').text = 'true'
    ET.SubElement(sensor, 'update_rate').text = _format_number(camera['update_rate_hz'])
    ET.SubElement(sensor, 'topic').text = camera['topic']
    specification = ET.SubElement(sensor, 'camera')
    ET.SubElement(specification, 'horizontal_fov').text = _format_number(camera['horizontal_fov_rad'])
    image = ET.SubElement(specification, 'image')
    ET.SubElement(image, 'width').text = str(camera['width_px'])
    ET.SubElement(image, 'height').text = str(camera['height_px'])
    ET.SubElement(image, 'format').text = 'R8G8B8'
    clip = ET.SubElement(specification, 'clip')
    ET.SubElement(clip, 'near').text = _format_number(camera['near_clip_m'])
    ET.SubElement(clip, 'far').text = _format_number(camera['far_clip_m'])
    for obj in data['objects']:
        model = ET.SubElement(world, 'model', name=obj['id'])
        ET.SubElement(model, 'static').text = 'true'
        ET.SubElement(model, 'pose').text = ' '.join(map(_format_number, obj['center_m'])) + ' 0 0 0'
        link = ET.SubElement(model, 'link', name='body')
        for kind in (['visual', 'collision'] if obj['collision'] else ['visual']):
            part = ET.SubElement(link, kind, name=kind)
            geo = ET.SubElement(part, 'geometry')
            ET.SubElement(ET.SubElement(geo, 'box'), 'size').text = ' '.join(map(_format_number, obj['size_m']))
            if kind == 'visual':
                material = ET.SubElement(part, 'material')
                ET.SubElement(material, 'diffuse').text = ' '.join(map(_format_number, obj['color']))
    ET.indent(sdf, space='  ')
    return ET.tostring(sdf, encoding='unicode', xml_declaration=True) + '\n'

def generate_browser(data):
    """Export centered boxes in the manifest world frame, without axis conversion."""
    validate(data)
    landmarks_path = ROOT / 'scene/fixtures/scene-landmarks.json'
    landmarks = json.loads(landmarks_path.read_text())
    camera = data['gazebo_sensor']
    focal_px = camera['width_px'] / (2 * math.tan(camera['horizontal_fov_rad'] / 2))
    scene = {
        'schema_version': 1, 'scene_id': data['scene_id'],
        'units': data['units'], 'frame': data['frame'],
        'geometry': 'centered axis-aligned boxes', 'lighting': data['lighting'],
        # The browser and SDF exports share this fixed observation contract.
        # It is a validation view, not a vehicle or policy camera.
        'validation_camera': {
            **camera,
            'frame_axes': {'forward': '+X', 'left': '+Y', 'up': '+Z'},
            'projection': 'pinhole, zero distortion',
            'intrinsics_px': {'fx': focal_px, 'fy': focal_px,
                              'cx': camera['width_px'] / 2,
                              'cy': camera['height_px'] / 2},
        },
        'landmarks': landmarks['landmarks'],
        **({'variation': data['variation']} if 'variation' in data else {}),
        'objects': [{'id': o['id'], 'center_m': o['center_m'],
                     'size_m': o['size_m'], 'color': o['color']}
                    for o in data['objects']],
    }
    return json.dumps(_canonicalize_numbers(scene), indent=2, ensure_ascii=False) + '\n'

def debug_report(data):
    """A readable diagnostic inventory, not a renderer or a collision test."""
    validate(data)
    rows = ''.join('<tr><td>' + html.escape(o['id']) + '</td><td>' +
                   html.escape(o['collision_role']) + '</td></tr>\n'
                   for o in data['objects'])
    return ('<!doctype html><meta charset="utf-8"><title>Scene collision roles</title>'
            '<h1>Scene collision roles (diagnostic)</h1>'
            '<p>decorative_only objects have no collision geometry. This is not a rendered scene.</p>'
            '<table><thead><tr><th>Object ID</th><th>Collision role</th></tr></thead><tbody>' +
            rows + '</tbody></table>\n')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--debug-report', type=Path, help='write a visible HTML inventory of collision roles')
    parser.add_argument('--service-yard', action='store_true', help='build the second scene family')
    args = parser.parse_args()
    if args.service_yard:
        data = json.loads((ROOT / 'scene/manifests/service-yard.json').read_text())
        outputs = [(ROOT / 'scene/worlds/service-yard.sdf', generate(data)),
                   (ROOT / 'web/public/scenes/service-yard.json', generate_browser(data))]
        for path, content in outputs:
            if args.check:
                if not path.exists() or path.read_text() != content:
                    raise SystemExit('generated output is stale: ' + str(path))
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
        print('service yard manifest valid; generated outputs ' + ('match' if args.check else 'written'))
        return
    data = json.loads(MANIFEST.read_text())
    result = generate(data)
    browser_result = generate_browser(data)
    low_sun_result = generate(low_sun_variant(data))
    low_sun_browser_result = generate_browser(low_sun_variant(data))
    if args.debug_report:
        args.debug_report.write_text(debug_report(data))
        print('wrote diagnostic report', args.debug_report)
        return
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != result:
            raise SystemExit('generated world is stale')
        if not BROWSER_OUTPUT.exists() or BROWSER_OUTPUT.read_text() != browser_result:
            raise SystemExit('generated browser scene is stale')
        if not LOW_SUN_OUTPUT.exists() or LOW_SUN_OUTPUT.read_text() != low_sun_result:
            raise SystemExit('generated low-sun world is stale')
        if not LOW_SUN_BROWSER_OUTPUT.exists() or LOW_SUN_BROWSER_OUTPUT.read_text() != low_sun_browser_result:
            raise SystemExit('generated low-sun browser scene is stale')
        print('scene manifest valid; generated worlds and browser scene match')
    else:
        OUTPUT.write_text(result)
        LOW_SUN_OUTPUT.write_text(low_sun_result)
        LOW_SUN_BROWSER_OUTPUT.write_text(low_sun_browser_result)
        BROWSER_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        BROWSER_OUTPUT.write_text(browser_result)
        print('wrote', OUTPUT.relative_to(ROOT))
        print('wrote', LOW_SUN_OUTPUT.relative_to(ROOT))
        print('wrote', LOW_SUN_BROWSER_OUTPUT.relative_to(ROOT))
        print('wrote', BROWSER_OUTPUT.relative_to(ROOT))

if __name__ == '__main__':
    main()
