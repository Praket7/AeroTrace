#!/usr/bin/env python3
"""Export a standalone report from a verified AeroTrace run bundle."""
import argparse
import html
import json
import math
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.bundle import BundleError, import_bundle
from aerotrace.telemetry_stream import read_records


def report(directory, *, verified_bundle=None):
    manifest, artifacts = verified_bundle if verified_bundle is not None else import_bundle(directory)
    path = manifest.get('artifacts', {}).get('telemetry')
    if path not in artifacts:
        raise BundleError('manifest telemetry artifact is missing from inventory')
    with tempfile.TemporaryDirectory() as tmp:
        stream = Path(tmp) / 'telemetry.jsonl'
        stream.write_bytes(artifacts[path])
        records = read_records(stream)
    rows = []
    skipped = 0
    for record in records:
        if record['kind'] != 'pose':
            continue
        position = record['measurements'].get('position', {})
        value = position.get('value')
        if (record['frame'] != 'world_ENU' or position.get('unit') != 'm'
                or not isinstance(value, list) or len(value) != 3):
            skipped += 1
            continue
        rows.append((record['source_time']['value'], record['source_time']['unit'],
                     record['source_time']['clock'], math.hypot(value[0], value[1])))
    esc = lambda value: html.escape(str(value), quote=True)
    config = html.escape(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True))
    events = html.escape(json.dumps([r for r in records if r['kind'] == 'event'], indent=2, sort_keys=True))
    table = ''.join('<tr><td>{}</td><td>{}</td><td>{}</td><td>{:.6g}</td></tr>'.format(
        esc(t), esc(unit), esc(clock), distance) for t, unit, clock, distance in rows)
    if not table:
        table = '<tr><td colspan="4">No eligible position samples</td></tr>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>AeroTrace evidence report</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:76rem;margin:2rem auto;padding:0 1rem;color:#17212b}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f3f5;padding:1rem}}table{{border-collapse:collapse}}td,th{{border:1px solid #aaa;padding:.4rem;text-align:left}}</style></head><body>
<h1>Experiment evidence report</h1><p>Run ID: <strong>{esc(manifest['run_id'])}</strong></p>
<h2>Evidence and limitations</h2><p>Provenance: {esc(manifest.get('provenance', 'Not declared'))}</p>
<p>This report contains one run; no baseline/treatment comparison or repeatability is established. It does not establish simulation, physical validation, mission success, collision clearance, dropped-frame count or policy execution. Missing or unrecorded information is not inferred. Bundle hashes detect changes but do not authenticate provenance.</p>
<h2>Configuration and run manifest</h2><pre>{config}</pre>
<h2>Metrics</h2><p>Horizontal distance from the world ENU origin, hypot(x, y), in metres. Each eligible pose is a sample; no interpolation, threshold, uncertainty or clock alignment is applied. Skipped pose samples: {skipped}. This is not a mission or tracking error metric.</p>
<table><thead><tr><th>Source time</th><th>Time unit</th><th>Clock</th><th>Distance (m)</th></tr></thead><tbody>{table}</tbody></table>
<h2>Events and failures</h2><p>Recorded events follow; absence of a failure event does not prove success.</p><pre>{events}</pre>
</body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', help='directory containing bundle.json')
    parser.add_argument('output', help='output HTML path (must not exist)')
    args = parser.parse_args()
    result = report(args.bundle)
    with open(args.output, 'x', encoding='utf-8', newline='\n') as output:
        output.write(result)


if __name__ == '__main__':
    main()
