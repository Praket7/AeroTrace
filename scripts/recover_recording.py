#!/usr/bin/env python3
"""Inspect or copy-recover an interrupted recording without changing its source."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.live_recorder import recover
from aerotrace.recording_lifecycle import inspect


def inspect_run(path):
    root = Path(path)
    state = inspect(root)
    status_path = root / 'recording-status.json'
    marker = None
    if status_path.exists():
        try:
            marker = json.loads(status_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError('recording-status.json is unreadable or invalid JSON') from exc
    events = root / 'events.jsonl'
    event_lines = None
    if events.exists():
        with events.open('rb') as stream:
            event_lines = sum(1 for _ in stream)
    return {'run_directory': str(root), **state, 'status_marker': marker,
            'events_file_present': events.exists(), 'event_lines': event_lines}


def recover_copy(source, destination, observed_utc):
    source = Path(source).resolve()
    destination = Path(destination).absolute()
    if source == destination.resolve(strict=False):
        raise ValueError('recovery destination must differ from source')
    if source in destination.parents:
        raise ValueError('recovery destination cannot be inside the source run')
    if not source.is_dir():
        raise FileNotFoundError(source)
    if inspect(source)['status'] != 'incomplete':
        raise ValueError('source run is not incomplete')
    if any(item.is_symlink() for item in (source, *source.rglob('*'))):
        raise ValueError('source run contains symlinks; refusing an ambiguous copy')
    shutil.copytree(source, destination)  # Exclusive destination creation; never merge.
    try:
        recover(destination, observed_utc)
    except Exception:
        # Keep the copied evidence for inspection if recovery itself fails.
        raise
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    inspect_parser = sub.add_parser('inspect', help='read lifecycle and event-file status')
    inspect_parser.add_argument('run_directory')
    recover_parser = sub.add_parser('recover', help='copy an incomplete run and mark the copy interrupted')
    recover_parser.add_argument('run_directory', help='original run; never modified')
    recover_parser.add_argument('--output', required=True, help='new, non-existing destination directory')
    recover_parser.add_argument('--observed-utc', required=True, help='recovery observation time, UTC ending in Z')
    args = parser.parse_args(argv)
    try:
        if args.command == 'inspect':
            result = inspect_run(args.run_directory)
        else:
            result = {'recovered_copy': str(recover_copy(args.run_directory, args.output, args.observed_utc))}
            result.update(inspect(args.output))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError) as exc:
        print(f'recovery error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
