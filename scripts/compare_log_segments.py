#!/usr/bin/env python3
"""Emit a descriptive report from two explicitly selected segment records."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.reference_comparison import compare_log_segments


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(f'usage: {Path(sys.argv[0]).name} selections.json')
    source = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    if not isinstance(source, dict) or set(source) != {'segments'} or not isinstance(source['segments'], list) or len(source['segments']) != 2:
        raise SystemExit('input must contain exactly two selected segments')
    print(json.dumps(compare_log_segments(*source['segments']), indent=2, sort_keys=True))
