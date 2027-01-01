#!/usr/bin/env python3
"""Build the original, visual-only X500 observer fixture in metres."""
import argparse
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'scene/observer/x500-observer.obj'
ROTOR_CENTERS = [(x, y, 0.06) for x, y in ((.174, -.174), (-.174, .174), (.174, .174), (-.174, -.174))]
ROTOR_DIAMETER = .2792307692307692


def parts():
    result = [('body', (0, 0, .007), (.20, .13, .07), 0)]
    for i, (x, y, z) in enumerate(ROTOR_CENTERS):
        angle = math.atan2(y, x)
        length = math.hypot(x, y)
        result += [(f'arm_{i}', (x/2, y/2, .032), (length, .025, .025), angle),
                   (f'motor_{i}', (x, y, .045), (.04, .04, .03), 0),
                   (f'rotor_{i}', (x, y, z), (ROTOR_DIAMETER, .017, .003), 0)]
    result += [('camera_mount', (.12, .03, -.047), (.05, .05, .038), 0),
               ('camera_lens', (.12, .03, -.071), (.025, .025, .01), 0)]
    return result


def generate():
    lines = ['# Original AeroTrace observer geometry, metres; body-frame +Z up',
             '# Visual only; not a sensor, collision model, or physical vehicle.']
    offset = 0
    for name, center, size, angle in parts():
        lines.append('o ' + name)
        c, s = math.cos(angle), math.sin(angle)
        for a, b, d in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                        (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)):
            x, y = a*size[0]/2, b*size[1]/2
            xyz = (center[0]+c*x-s*y, center[1]+s*x+c*y, center[2]+d*size[2]/2)
            lines.append('v ' + ' '.join(f'{v:.9f}' for v in xyz))
        for face in ((1,4,3,2),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)):
            lines.append('f ' + ' '.join(str(offset + n) for n in face))
        offset += 8
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = generate()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != result:
            raise SystemExit('observer mesh is stale')
        print('observer mesh matches generator')
    else:
        OUTPUT.write_text(result)
        print('wrote', OUTPUT.relative_to(ROOT))


if __name__ == '__main__':
    main()
