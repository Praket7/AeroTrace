#!/usr/bin/env python3
"""Build a human-review HTML comparison for authored courtyard reference views."""
import argparse
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ('establishing', 'low_approach', 'facade', 'downward_pad', 'shadowed')
EXPECTED = ROOT / 'docs/visual-references/02-courtyard-appearance.png'


def build_report(capture_dir, expected_path=EXPECTED):
    capture_dir = Path(capture_dir)
    expected_path = Path(expected_path)
    expected_exists = expected_path.is_file()
    sections = []
    for view in VIEWS:
        actual = capture_dir / f'{view}.png'
        expected_cell = (f'<img src="{html.escape(str(expected_path.resolve()))}" alt="Expected composition">'
                         if expected_exists else '<p class="missing">Missing expected composition</p>')
        actual_cell = (f'<img src="{html.escape(str(actual.resolve()))}" alt="Actual {view} capture">'
                       if actual.is_file() else '<p class="missing">Missing actual capture</p>')
        status = 'inputs available for human review' if expected_exists and actual.is_file() else 'incomplete: capture or expected image missing'
        sections.append(f'<section><h2>{view}</h2><p>{status}. No visual approval is inferred.</p>'
                        f'<div class="pair"><figure><figcaption>Expected composition</figcaption>{expected_cell}</figure>'
                        f'<figure><figcaption>Actual capture</figcaption>{actual_cell}</figure></div></section>')
    return '<!doctype html><meta charset="utf-8"><title>AeroTrace visual reference review</title>' \
           '<style>body{font:16px sans-serif;margin:2rem;background:#16191d;color:#eee}section{margin:2rem 0} .pair{display:grid;grid-template-columns:1fr 1fr;gap:1rem}figure{margin:0}img{width:100%;height:auto}.missing{padding:4rem;background:#292d33;color:#ffcf78}</style>' \
           '<h1>Visual reference review</h1><p>Compare composition and record human findings separately. This report does not approve appearance.</p>' + ''.join(sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture_dir', type=Path, help='directory containing <view_id>.png captures')
    parser.add_argument('--expected', type=Path, default=EXPECTED, help='expected courtyard composition image')
    parser.add_argument('--output', type=Path, required=True, help='HTML report path')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_report(args.capture_dir, args.expected), encoding='utf-8')
    print(f'wrote {args.output}; review is human-only')


if __name__ == '__main__':
    main()
