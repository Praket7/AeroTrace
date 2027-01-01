#!/usr/bin/env python3
"""Run paired synthetic delay trials; write status snapshots as JSON."""
import argparse
import json
from pathlib import Path
import signal
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.batch_queue import run_batch
from perturbation_sweep import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pairs', type=int, default=2)
    parser.add_argument('--output', type=Path, required=True, help='new JSON status file')
    args = parser.parse_args()
    if not 1 <= args.pairs <= 20:
        parser.error('--pairs must be between 1 and 20')
    # Reserve the destination before starting, without overwriting existing evidence.
    with args.output.open('x', encoding='utf-8'):
        pass
    cancel = threading.Event()
    previous = signal.signal(signal.SIGINT, lambda signum, frame: cancel.set())
    def snapshot(runs):
        data = {'evidence_type': 'synthetic_open_loop_fixture',
                'fixed_factors': 'same generated synthetic images and delivery times',
                'changed_factor': 'policy input delay: 0 ns baseline, 10 ns treatment',
                'runs': runs}
        # Replace only our own reserved file with a complete snapshot.
        temp = args.output.with_name(args.output.name + '.tmp')
        with temp.open('x', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.write('\n')
        temp.replace(args.output)
    def trial(pair, condition, token):
        fixture = run()
        delay = 0 if condition == 'baseline' else 10
        return next(t for t in fixture['trials'] if t['config'].get('delay_ns') == delay and t['config']['kind'] == 'delay')
    try:
        runs = run_batch(args.pairs, trial, cancel, snapshot)
    finally:
        signal.signal(signal.SIGINT, previous)
    return 1 if any(r['status'] != 'completed' for r in runs) else 0


if __name__ == '__main__':
    sys.exit(main())
