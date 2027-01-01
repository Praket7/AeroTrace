#!/usr/bin/env python3
"""Run a command declared by a digest-pinned experiment manifest."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aerotrace.experiment_reproduction import reproduce


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="version 1 JSON manifest")
    parser.add_argument("--output", required=True, type=Path, help="new directory for reproduction evidence")
    args = parser.parse_args()
    report = reproduce(args.manifest, args.output)
    print(f"returncode={report['returncode']} config_sha256={report['fixed_config_sha256']} evidence={args.output / 'reproduction.json'}")
    return report["returncode"]


if __name__ == "__main__":
    raise SystemExit(main())
