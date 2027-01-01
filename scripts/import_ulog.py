#!/usr/bin/env python3
"""Print a JSON import of a local PX4 ULog."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.ulog_import import import_ulog, ULogImportError

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('path', help='local ULog file')
args = parser.parse_args()
try:
    print(json.dumps(import_ulog(args.path), allow_nan=False, indent=2))
except ULogImportError as exc:
    print('ULog import failed: %s' % exc, file=sys.stderr)
    sys.exit(1)
