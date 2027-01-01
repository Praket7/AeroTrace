#!/usr/bin/env python3
"""Generate an isolated, visual-only metric checkerboard SDF world."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'scene/calibration/target.json'
WORLD = ROOT / 'scene/calibration/target.sdf'


def generate(data):
    target = data['target']
    size, cols, rows, z = (target[k] for k in ('square_size_m', 'columns', 'rows', 'surface_z_m'))
    sdf = ET.Element('sdf', version='1.8')
    world = ET.SubElement(sdf, 'world', name='calibration_target')
    scene = ET.SubElement(world, 'scene')
    ET.SubElement(scene, 'ambient').text = '1 1 1 1'
    ET.SubElement(scene, 'background').text = '0.4 0.4 0.4 1'
    # Square tops coincide with the target plane; no collisions or vehicle are implied.
    for row in range(rows):
        for col in range(cols):
            model = ET.SubElement(world, 'model', name=f'square_{row}_{col}')
            ET.SubElement(model, 'static').text = 'true'
            x = (col + .5 - cols / 2) * size
            y = (rows / 2 - row - .5) * size
            ET.SubElement(model, 'pose').text = f'{x} {y} {z - .005} 0 0 0'
            visual = ET.SubElement(ET.SubElement(model, 'link', name='body'), 'visual', name='visual')
            ET.SubElement(ET.SubElement(ET.SubElement(visual, 'geometry'), 'box'), 'size').text = f'{size} {size} 0.01'
            material = ET.SubElement(visual, 'material')
            color = '0.05 0.05 0.05 1' if (row + col) % 2 == 0 else '0.95 0.95 0.95 1'
            ET.SubElement(material, 'ambient').text = color
            ET.SubElement(material, 'diffuse').text = color
    # A red cross at world origin is visible in the calibration world only.
    for name, dims in [('x', '0.08 0.01 0.002'), ('y', '0.01 0.08 0.002')]:
        model = ET.SubElement(world, 'model', name='origin_' + name)
        ET.SubElement(model, 'static').text = 'true'
        ET.SubElement(model, 'pose').text = f'0 0 {z + .001} 0 0 0'
        visual = ET.SubElement(ET.SubElement(model, 'link', name='body'), 'visual', name='visual')
        ET.SubElement(ET.SubElement(ET.SubElement(visual, 'geometry'), 'box'), 'size').text = dims
        material = ET.SubElement(visual, 'material')
        ET.SubElement(material, 'ambient').text = '1 0 0 1'
        ET.SubElement(material, 'diffuse').text = '1 0 0 1'
    ET.indent(sdf, space='  ')
    return ET.tostring(sdf, encoding='unicode', xml_declaration=True) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = generate(json.loads(FIXTURE.read_text()))
    if args.check:
        if not WORLD.exists() or WORLD.read_text() != result:
            raise SystemExit('calibration world is stale')
        print('calibration world matches fixture')
    else:
        WORLD.write_text(result)
        print('wrote scene/calibration/target.sdf')


if __name__ == '__main__':
    main()
