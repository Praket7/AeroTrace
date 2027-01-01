"""Sequential, bounded paired trial queue with cooperative cancellation."""
from datetime import datetime, timezone

MAX_PAIRS = 20


class Cancelled(Exception):
    """Raised by a runner that has cooperatively stopped without a result."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def run_batch(pair_count, runner, cancel, on_update=lambda runs: None):
    """Run baseline then treatment for each pair; runner receives (pair, condition, cancel).

    Cancellation prevents starting further runs. A runner can raise Cancelled after
    cleaning up; if it returns normally its completed result is retained.
    """
    if type(pair_count) is not int or not 1 <= pair_count <= MAX_PAIRS:
        raise ValueError(f'pair_count must be an integer from 1 to {MAX_PAIRS}')
    runs = [{'run_id': f'pair-{i:02d}-{condition}', 'pair_id': i,
             'condition': condition, 'status': 'queued'}
            for i in range(1, pair_count + 1) for condition in ('baseline', 'treatment')]
    on_update(runs)
    for run in runs:
        if cancel.is_set():
            run.update(status='cancelled', finished_at_utc=_now())
        else:
            run.update(status='running', started_at_utc=_now())
            on_update(runs)
            try:
                result = runner(run['pair_id'], run['condition'], cancel)
            except Cancelled:
                run.update(status='cancelled', finished_at_utc=_now())
            except Exception as exc:
                run.update(status='failed', finished_at_utc=_now(),
                           error={'type': type(exc).__name__, 'message': str(exc)})
            else:
                run.update(status='completed', finished_at_utc=_now(), result=result)
        on_update(runs)
    return runs
