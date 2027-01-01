#!/usr/bin/env python3
"""Export a standalone report from a verified AeroTrace run bundle."""
import argparse
import html
import json
import math
from pathlib import Path
import sys
import tempfile
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.bundle import BundleError, import_bundle
from aerotrace.telemetry_stream import read_records


def paired_report(data):
    """Render explicit paired measurements; values remain attributed to supplied evidence."""
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'comparison_mode', 'pairs'}
            or data['schema_version'] != 2
            or data['comparison_mode'] not in ('frozen_input_replay', 'closed_loop_intervention')):
        raise ValueError('paired input must contain schema_version 2, a supported comparison_mode and pairs')
    mode = data['comparison_mode']
    pairs = data['pairs']
    if not isinstance(pairs, list) or not pairs:
        raise ValueError('pairs must be a nonempty list')
    esc = lambda value: html.escape(str(value), quote=True)
    seen = set()
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != {'pair_id', 'baseline', 'treatment'}:
            raise ValueError('each pair requires pair_id, baseline and treatment')
        if not isinstance(pair['pair_id'], str) or not pair['pair_id'].strip() or pair['pair_id'] in seen:
            raise ValueError('pair IDs must be nonempty and unique')
        seen.add(pair['pair_id'])
        for arm_name in ('baseline', 'treatment'):
            arm = pair[arm_name]
            if not isinstance(arm, dict) or set(arm) != {'run_id', 'evidence', 'trajectory_error_m', 'policy_latency_ms', 'outcome'}:
                raise ValueError(f'{arm_name} requires run_id, evidence and all three metrics')
            if not isinstance(arm['run_id'], str) or not arm['run_id'].strip():
                raise ValueError('run IDs must be nonempty')
            href = arm['evidence']
            if not isinstance(href, str) or not (href.startswith('#') or href.startswith('https://')) or re.search(r'[\s"<>]', href):
                raise ValueError('evidence must be an HTTPS URL or local fragment')
            for key in ('trajectory_error_m', 'policy_latency_ms'):
                value = arm[key]
                if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                    raise ValueError(f'{key} must be a nonnegative finite number or null')
            if arm['outcome'] not in ('success', 'failure', None):
                raise ValueError('outcome must be success, failure or null')
            if mode == 'frozen_input_replay' and arm['outcome'] is not None:
                raise ValueError('frozen-input replay cannot declare mission outcomes')

    charts = []
    for key, label, unit in (('trajectory_error_m', 'Trajectory error', 'm'),
                             ('policy_latency_ms', 'Policy latency', 'ms'),
                             ('outcome', 'Mission outcome', 'success / failure')):
        values = [(p, role, p[role][key]) for p in pairs for role in ('baseline', 'treatment') if p[role][key] is not None]
        numbers = [float(value == 'success') if key == 'outcome' else value for _, _, value in values]
        max_value = max(numbers, default=1) or 1
        width, height = 640, max(100, 42 * len(pairs) + 42)
        marks = []
        for index, pair in enumerate(pairs):
            y = 28 + index * 42
            marks.append(f'<text x="4" y="{y + 4}">{esc(pair["pair_id"])}</text>')
            for role, dy, color in (('baseline', -7, '#235c93'), ('treatment', 7, '#a24729')):
                value = pair[role][key]
                if value is None:
                    continue
                number = float(value == 'success') if key == 'outcome' else value
                x = 150 + (width - 180) * number / max_value
                marks.append(f'<a href="{esc(pair[role]["evidence"])}" aria-label="{esc(pair[role]["run_id"])} {esc(label)} {esc(value)}"><circle cx="{x:.2f}" cy="{y + dy}" r="5" fill="{color}"/><title>{esc(pair[role]["run_id"])}: {esc(value)} {esc(unit)}</title></circle></a>')
        charts.append(f'<section><h3>{label} ({unit})</h3><svg role="img" aria-label="{label} for paired runs" viewBox="0 0 {width} {height}" width="100%" height="{height}">{"".join(marks)}</svg><p>Blue: baseline; rust: treatment. Missing values are omitted, not imputed. Select a point to open its declared evidence.</p></section>')
    evidence = ''.join(f'<li id="{esc(arm["evidence"][1:])}">{esc(arm["run_id"])}: <a href="{esc(arm["evidence"])}">source evidence</a></li>' for pair in pairs for arm in (pair['baseline'], pair['treatment']) if arm['evidence'].startswith('#'))
    mode_label = ('Frozen-input replay: repeated policy evaluations use supplied inputs; this describes output differences only and cannot establish mission intervention effects.'
                  if mode == 'frozen_input_replay' else
                  'Closed-loop intervention: this label declares that arms are intended as interventions, but supplied measurements and pairings are not independently verified; this report does not establish causation.')
    outcome_note = ('Outcome plots encode success as 1 and failure as 0.' if mode == 'closed_loop_intervention'
                    else 'Mission outcomes are not part of frozen-input replay.')
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Paired experiment report</title><style>body{font:16px/1.5 system-ui,sans-serif;max-width:76rem;margin:2rem auto;padding:0 1rem;color:#17212b}svg{overflow:visible}section{border-top:1px solid #bbb;padding:.5rem 0}</style><h1>Paired experiment report</h1><p>Comparison mode: <strong>' + esc(mode) + '</strong>. ' + esc(mode_label) + '</p><p>Measurements and evidence links are supplied by the input document; this report does not derive or independently validate them. Pairing is by pair_id. Missing values remain gaps.</p><p>Trajectory error is in metres; policy latency is in milliseconds. ' + esc(outcome_note) + '</p>' + ''.join(charts) + ('<h2>Evidence anchors</h2><ul>' + evidence + '</ul>' if evidence else '') + '</html>'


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
    parser.add_argument('--paired-json', help='optional version 1 paired measurements JSON')
    args = parser.parse_args()
    result = paired_report(json.loads(Path(args.paired_json).read_text(encoding='utf-8'))) if args.paired_json else report(args.bundle)
    with open(args.output, 'x', encoding='utf-8', newline='\n') as output:
        output.write(result)


if __name__ == '__main__':
    main()
