#!/usr/bin/env python3
"""Validate the original-geometry manifest and generate a deterministic SDF world."""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/courtyard.json'
OUTPUT = ROOT / 'scene/worlds/courtyard.sdf'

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
        if any(center - size / 2 < lo - 1e-12 or center + size / 2 > hi + 1e-12
               for center, size, lo, hi in zip(obj['center_m'], obj['size_m'], bounds['min'], bounds['max'])):
            raise ValueError('object outside world bounds: ' + obj['id'])
    objects = {obj['id']: obj for obj in data['objects']}
    regions = data.get('ground_regions', [])
    if {r.get('material') for r in regions} != {'concrete', 'asphalt', 'gravel'} or len(regions) != 3:
        raise ValueError('three distinct ground materials required')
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

def generate(data):
    validate(data)
    sdf = ET.Element('sdf', version='1.8')
    world = ET.SubElement(sdf, 'world', name=data['scene_id'])
    scene = ET.SubElement(world, 'scene')
    ET.SubElement(scene, 'ambient').text = '0.45 0.45 0.45 1'
    ET.SubElement(scene, 'background').text = '0.65 0.72 0.78 1'
    light = ET.SubElement(world, 'light', name='sun', type='directional')
    ET.SubElement(light, 'pose').text = '0 0 20 0 0 0'
    ET.SubElement(light, 'diffuse').text = '0.8 0.8 0.8 1'
    ET.SubElement(light, 'direction').text = '-0.5 0.3 -1'
    ET.SubElement(light, 'cast_shadows').text = 'true'
    for obj in data['objects']:
        model = ET.SubElement(world, 'model', name=obj['id'])
        ET.SubElement(model, 'static').text = 'true'
        ET.SubElement(model, 'pose').text = ' '.join(map(str, obj['center_m'])) + ' 0 0 0'
        link = ET.SubElement(model, 'link', name='body')
        for kind in (['visual', 'collision'] if obj['collision'] else ['visual']):
            part = ET.SubElement(link, kind, name=kind)
            geo = ET.SubElement(part, 'geometry')
            ET.SubElement(ET.SubElement(geo, 'box'), 'size').text = ' '.join(map(str, obj['size_m']))
            if kind == 'visual':
                material = ET.SubElement(part, 'material')
                ET.SubElement(material, 'diffuse').text = ' '.join(map(str, obj['color']))
    ET.indent(sdf, space='  ')
    return ET.tostring(sdf, encoding='unicode', xml_declaration=True) + '\n'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = generate(json.loads(MANIFEST.read_text()))
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != result:
            raise SystemExit('generated world is stale')
        print('scene manifest valid; generated world matches')
    else:
        OUTPUT.write_text(result)
        print('wrote', OUTPUT.relative_to(ROOT))

if __name__ == '__main__':
    main()
