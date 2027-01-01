#!/usr/bin/env python3
"""Export and independently verify a portable paired experiment review bundle."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.experiment_report import paired_report


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source_bytes):
    data = json.loads(source_bytes.decode('utf-8'))
    report = paired_report(data).encode('utf-8')
    artifacts = {'paired-input.json': source_bytes, 'report.html': report}
    manifest = {'format': 'aerotrace-review-bundle', 'version': 1,
                'comparison_mode': data['comparison_mode'],
                'source_links': sorted({arm['evidence'] for pair in data['pairs']
                                        for arm in (pair['baseline'], pair['treatment'])}),
                'artifacts': {name: sha(raw) for name, raw in sorted(artifacts.items())}}
    return artifacts, (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()


def export(source, destination):
    destination = Path(destination)
    artifacts, manifest = build(Path(source).read_bytes())
    destination.mkdir()
    for name, raw in artifacts.items():
        (destination / name).write_bytes(raw)
    (destination / 'review-manifest.json').write_bytes(manifest)


def verify(directory):
    root = Path(directory)
    def read_regular(name):
        path = root / name
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f'{name} is not a regular file')
        return path.read_bytes()
    manifest = json.loads(read_regular('review-manifest.json').decode('utf-8'))
    if (not isinstance(manifest, dict) or set(manifest) !=
            {'format', 'version', 'comparison_mode', 'source_links', 'artifacts'} or
            manifest['format'] != 'aerotrace-review-bundle' or type(manifest['version']) is not int or manifest['version'] != 1 or
            set(manifest['artifacts']) != {'paired-input.json', 'report.html'}):
        raise ValueError('invalid review manifest')
    content = {name: read_regular(name) for name in manifest['artifacts']}
    if any(sha(content[name]) != digest for name, digest in manifest['artifacts'].items()):
        raise ValueError('review artifact SHA-256 mismatch')
    expected, _ = build(content['paired-input.json'])
    if content['report.html'] != expected['report.html']:
        raise ValueError('report does not match paired input')
    data = json.loads(content['paired-input.json'].decode('utf-8'))
    links = sorted({arm['evidence'] for pair in data['pairs']
                    for arm in (pair['baseline'], pair['treatment'])})
    if links != manifest['source_links'] or data['comparison_mode'] != manifest['comparison_mode']:
        raise ValueError('manifest source links or comparison mode mismatch')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    out = sub.add_parser('export'); out.add_argument('paired_json'); out.add_argument('directory')
    check = sub.add_parser('verify'); check.add_argument('directory')
    args = parser.parse_args()
    if args.command == 'export':
        export(args.paired_json, args.directory)
    else:
        manifest = verify(args.directory)
        print(f"verified {len(manifest['artifacts'])} artifacts; checksums and report/input match")


if __name__ == '__main__':
    main()
