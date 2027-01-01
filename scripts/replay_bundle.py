#!/usr/bin/env python3
"""Replay a verified bundle at one or more simulation-time cursors."""
import argparse
import json
import sys
from pathlib import Path

# Support direct execution by absolute path from outside the checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.bundle_replay import seek


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", help="directory containing bundle.json")
    parser.add_argument("--seek-ns", type=int, action="append", required=True,
                        help="inclusive simulation-time cursor in nanoseconds (repeatable)")
    args = parser.parse_args(argv)
    result = {"bundle": args.bundle, "seeks": [seek(args.bundle, time_ns) for time_ns in args.seek_ns]}
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
