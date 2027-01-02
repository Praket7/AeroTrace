#!/usr/bin/env python3
"""Export one finalized native recording to a verified replay bundle."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.native_export import export_native_recording


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", help="finalized native recording directory")
    parser.add_argument("output", help="new bundle directory; must not exist")
    parser.add_argument("--max-bytes", type=int, default=64 * 1024 * 1024)
    args = parser.parse_args(argv)
    print(export_native_recording(args.recording, args.output, max_bytes=args.max_bytes))


if __name__ == "__main__":
    main()
