"""Held-out baseline mission outcome and outcome-coverage metrics."""
import json
from pathlib import Path


def evaluate(manifest):
    """Summarize labeled sequence outcomes; unlabeled trials remain uncovered."""
    data = json.loads(Path(manifest).read_text()) if isinstance(manifest, (str, Path)) else manifest
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('manifest version must be 1')
    if data.get('policy_kind') != 'baseline' or data.get('split') != 'held_out':
        raise ValueError('manifest must identify the baseline policy and held_out split')
    sequences = data.get('sequences')
    if not isinstance(sequences, list) or not sequences:
        raise ValueError('manifest must contain nonempty sequences')
    reports = []
    ids = set()
    for row in sequences:
        if not isinstance(row, dict):
            raise ValueError('each sequence must be an object')
        sid = row.get('sequence_id')
        if not isinstance(sid, str) or not sid.strip() or sid in ids:
            raise ValueError('sequence_id values must be nonempty and unique')
        ids.add(sid)
        outcome = row.get('outcome')
        if outcome not in (None, 'success', 'failure'):
            raise ValueError(f'invalid outcome for sequence {sid}')
        basis = row.get('outcome_basis')
        if outcome is not None and (not isinstance(basis, str) or not basis.strip()):
            raise ValueError(f'labeled outcome for sequence {sid} needs outcome_basis')
        reports.append({'sequence_id': sid, 'outcome': outcome,
                        'outcome_basis': basis if outcome is not None else None})
    total, covered = len(reports), sum(r['outcome'] is not None for r in reports)
    successes = sum(r['outcome'] == 'success' for r in reports)
    failures = sum(r['outcome'] == 'failure' for r in reports)
    return {'kind': 'held_out_baseline_mission_evaluation',
            'data_kind': data.get('data_kind', 'unspecified'),
            'policy_kind': 'baseline', 'split': 'held_out',
            'metrics': {'sequences_total': total, 'sequences_with_labeled_outcome': covered,
                        'outcome_coverage': covered / total,
                        'successes': successes, 'failures': failures,
                        'success_rate_labeled': successes / covered if covered else None,
                        'failure_rate_labeled': failures / covered if covered else None},
            'sequences': reports}
