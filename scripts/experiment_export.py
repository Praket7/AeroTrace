#!/usr/bin/env python3
"""Export, annotate, or validate and re-export an experiment interchange file."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.bundle import import_bundle
from aerotrace.experiment_export import dumps, loads, _object
from experiment_report import report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    export = sub.add_parser('export')
    export.add_argument('bundle')
    export.add_argument('annotations', help='UTF-8 JSON array of review notes')
    export.add_argument('output')
    reimport = sub.add_parser('reimport')
    reimport.add_argument('input')
    reimport.add_argument('output')
    annotate = sub.add_parser('annotate', help='append a review note to an existing export')
    annotate.add_argument('input')
    annotate.add_argument('output', help='new output file (must not exist)')
    annotate.add_argument('--author', required=True)
    annotate.add_argument('--text', required=True)
    annotate.add_argument('--time', required=True, type=int, help='nonnegative timestamp in the specified unit')
    annotate.add_argument('--unit', required=True, choices=('ns', 'us', 'ms', 's'))
    annotate.add_argument('--clock', required=True, help='source clock domain')
    args = parser.parse_args()
    if args.command == 'export':
        verified_bundle = import_bundle(args.bundle)
        manifest, _ = verified_bundle
        notes = json.loads(Path(args.annotations).read_text(encoding='utf-8'), object_pairs_hook=_object)
        document = {'format': 'aerotrace-experiment-export', 'version': 1,
                    'run_id': manifest['run_id'], 'report_html': report(args.bundle, verified_bundle=verified_bundle),
                    'annotations': notes}
    else:
        document = loads(Path(args.input).read_text(encoding='utf-8'))
        if args.command == 'annotate':
            document['annotations'].append({'run_id': document['run_id'], 'author': args.author,
                                            'text': args.text, 'time': {'value': args.time,
                                            'unit': args.unit, 'clock': args.clock}})
    result = dumps(document)
    with open(args.output, 'x', encoding='utf-8', newline='\n') as output:
        output.write(result)


if __name__ == '__main__':
    main()
