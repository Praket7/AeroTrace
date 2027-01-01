"""Compare caller-supplied mission outcomes without inferring missing values."""
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class RunOutcome:
    run_id: str
    status: str | None
    duration_ns: int | None
    dwell_ns: int | None
    failure_reason: str | None = None


def compare_mission_outcomes(runs):
    """Return individual outcomes and summaries; None denotes undefined metrics."""
    rows, ids = [], set()
    for run in runs:
        if not isinstance(run, RunOutcome):
            raise ValueError('runs must contain RunOutcome instances')
        if not isinstance(run.run_id, str) or not run.run_id.strip() or run.run_id in ids:
            raise ValueError('run IDs must be nonempty and unique')
        ids.add(run.run_id)
        if run.status not in ('success', 'failure', 'running', None):
            raise ValueError('invalid status')
        for value in (run.duration_ns, run.dwell_ns):
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise ValueError('durations must be nonnegative integer nanoseconds or None')
        if run.failure_reason is not None and (not isinstance(run.failure_reason, str) or not run.failure_reason.strip()):
            raise ValueError('failure reason must be nonempty or None')
        if run.status != 'failure' and run.failure_reason is not None:
            raise ValueError('failure reason requires failure status')
        rows.append({'run_id': run.run_id, 'status': run.status,
                     'success': None if run.status in (None, 'running') else run.status == 'success',
                     'duration_ns': run.duration_ns, 'dwell_ns': run.dwell_ns,
                     'failure_reason': run.failure_reason})
    terminal = [row for row in rows if row['success'] is not None]
    failures = [row for row in rows if row['success'] is False]
    reasons = Counter(row['failure_reason'] for row in failures if row['failure_reason'] is not None)
    return {'time_unit': 'ns', 'runs': rows, 'run_count': len(rows),
            'terminal_count': len(terminal), 'success_count': sum(row['success'] for row in terminal),
            'success_rate': (sum(row['success'] for row in terminal) / len(terminal)) if terminal else None,
            'failure_reason_counts': dict(sorted(reasons.items())),
            'failure_reason_undefined_count': sum(row['failure_reason'] is None for row in failures)}
