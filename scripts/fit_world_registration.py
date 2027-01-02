#!/usr/bin/env python3
"""Offline translation-only registration from explicitly paired ENU/NED samples."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.native_preparation import PreparationError, world_registration

ROT = [[0, 1, 0], [1, 0, 0], [0, 0, -1]]


def fit_document(data, evidence_sha256, *, max_heldout_m):
    if not isinstance(data, dict) or data.get('axes_aligned') is not True:
        raise PreparationError('caller must explicitly declare axes_aligned=true')
    if data.get('acquisition_clock_provenance') not in ('shared_clock', 'paired_clock_mapping'):
        raise PreparationError('explicit acquisition_clock_provenance is required; arrival pairing is invalid')
    uncertainty = data.get('clock_uncertainty_ms')
    if isinstance(uncertainty, bool) or not isinstance(uncertainty, (int, float)) or not math.isfinite(uncertainty) or uncertainty < 0:
        raise PreparationError('clock_uncertainty_ms must be finite and nonnegative')
    world_id, px4_id = data.get('world_origin_id'), data.get('px4_origin_id')
    if not all(isinstance(x, str) and x.strip() for x in (world_id, px4_id)):
        raise PreparationError('world_origin_id and px4_origin_id are required')
    rows = data.get('pairs')
    if not isinstance(rows, list) or len(rows) < 4:
        raise PreparationError('at least four explicit paired samples are required')
    fit, held = [], []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.get('split') not in ('fit', 'heldout'):
            raise PreparationError('each pair requires an explicit fit or heldout split')
        if row.get('pair_id') in seen or not isinstance(row.get('pair_id'), str) or not row['pair_id']:
            raise PreparationError('pair_id values must be unique nonempty strings')
        seen.add(row['pair_id'])
        try:
            enu, ned = row['world_enu_m'], row['px4_local_ned_m']
            if len(enu) != 3 or len(ned) != 3: raise ValueError
            vals = [float(x) for x in enu + ned]
            if not all(math.isfinite(x) for x in vals): raise ValueError
        except (KeyError, TypeError, ValueError):
            raise PreparationError('each pair needs finite three-value ENU and NED positions')
        # R is fixed ENU→NED: (E,N,U) maps to (N,E,-U).
        rotated = [vals[1], vals[0], -vals[2]]
        (fit if row['split'] == 'fit' else held).append(([vals[3+i] - rotated[i] for i in range(3)], row['pair_id']))
    if len(fit) < 3 or not held:
        raise PreparationError('need at least three fit pairs and one heldout pair')
    translation = [sum(v[i] for v, _ in fit) / len(fit) for i in range(3)]
    residuals = []
    for group, name in ((fit, 'fit'), (held, 'heldout')):
        for delta, pair_id in group:
            error = math.sqrt(sum((delta[i] - translation[i])**2 for i in range(3)))
            residuals.append({'pair_id': pair_id, 'split': name, 'residual_m': error})
    held_max = max(r['residual_m'] for r in residuals if r['split'] == 'heldout')
    if not math.isfinite(max_heldout_m) or max_heldout_m < 0 or held_max > max_heldout_m:
        raise PreparationError(f'heldout residual {held_max:.6g} m exceeds limit {max_heldout_m} m')
    registration = world_registration(world_origin_id=world_id, px4_origin_id=px4_id,
        rotation_ned_from_enu=ROT, translation_ned_m=translation,
        provenance={'method': 'fixed aligned ENU-to-NED rotation; mean translation from explicit fit pairs',
                    'source': 'explicit paired position evidence', 'evidence_sha256': evidence_sha256},
        valid_from_utc=data.get('valid_from_utc'))
    return registration, {'pair_count': len(rows), 'fit_count': len(fit), 'heldout_count': len(held),
        'clock_provenance': data['acquisition_clock_provenance'], 'clock_uncertainty_ms': uncertainty,
        'residuals': residuals, 'fit_rms_m': math.sqrt(sum(r['residual_m']**2 for r in residuals if r['split']=='fit') / len(fit)),
        'heldout_max_m': held_max, 'heldout_limit_m': max_heldout_m,
        'limitations': 'Translation-only fit; fixed aligned axes; clock uncertainty is declared, not validated. Never pair by arrival or reuse historical simulation origins for live calibration.'}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', type=Path); p.add_argument('--registration', required=True, type=Path)
    p.add_argument('--report', required=True, type=Path); p.add_argument('--max-heldout-m', required=True, type=float)
    a = p.parse_args(argv)
    raw = a.input.read_bytes()
    try:
        registration, report = fit_document(json.loads(raw), hashlib.sha256(raw).hexdigest(), max_heldout_m=a.max_heldout_m)
        # Emit the raw keyword document consumed by world_registration(**json).
        transform = registration['transform']
        a.registration.write_text(json.dumps({
            'world_origin_id': registration['transform']['world_origin_id'],
            'px4_origin_id': registration['transform']['px4_origin_id'],
            'rotation_ned_from_enu': transform['rotation_ned_from_enu'],
            'translation_ned_m': transform['translation_ned_m'],
            'valid_from_utc': registration.get('valid_from_utc'),
            'provenance': registration['provenance']}, indent=2) + '\n', encoding='utf-8')
        a.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, TypeError) as exc:
        p.error(str(exc))


if __name__ == '__main__': main()
