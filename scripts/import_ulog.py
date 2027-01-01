#!/usr/bin/env python3
"""Privacy-filter and print or save an imported local PX4 ULog as JSON."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.ulog_import import import_ulog, privacy_safe_export, ULogImportError

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('path', help='local ULog file')
parser.add_argument('--output', help='write privacy-filtered JSON to this local file instead of stdout')
args = parser.parse_args()
try:
    payload = json.dumps(privacy_safe_export(import_ulog(args.path)), allow_nan=False, indent=2) + '\n'
    if args.output:
        Path(args.output).write_text(payload, encoding='utf-8')
    else:
        print(payload, end='')
except ULogImportError as exc:
    print('ULog import failed: %s' % exc, file=sys.stderr)
    sys.exit(1)
