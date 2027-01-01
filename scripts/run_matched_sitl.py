#!/usr/bin/env python3
"""Sequentially invoke a local SITL mission adapter with locked pair inputs."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aerotrace.matched_sitl_runner import run_pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="new evidence directory; must not exist")
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--delay-ns", required=True, type=int)
    parser.add_argument("--fixed-config", required=True, type=Path,
                        help="JSON object for all mission settings held fixed")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="mission adapter command after --; receives AEROTRACE_* environment")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        config = json.loads(args.fixed_config.read_text(encoding="utf-8"))
        report = run_pair(command, args.output, args.seed, args.delay_ns, config)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if len(report["runs"]) == 2 and all(row["returncode"] == 0 for row in report["runs"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
