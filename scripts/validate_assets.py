#!/usr/bin/env python3
"""Fail closed when a public build input is untracked, changed, or unlicensed."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/public-assets.json'


def validate(root, manifest):
    issues = []
    if not isinstance(manifest, dict) or not isinstance(manifest.get('files'), list):
        return ['files must be a list']
    declared = {}
    for record in manifest['files']:
        if not isinstance(record, dict) or not isinstance(record.get('path'), str):
            issues.append('asset record missing path')
            continue
        path = record['path']
        if path in declared:
            issues.append(f'{path}: duplicate record')
        declared[path] = record
    found = set()
    for path in manifest.get('recursive', []):
        base = root / path
        if not base.is_dir():
            issues.append(f'{path}: recursive build input missing')
            continue
        found.update(p.relative_to(root).as_posix() for p in base.rglob('*') if p.is_file())
    for path in declared:
        if (root / path).is_file():
            found.add(path)
        else:
            issues.append(f'{path}: build input missing')
    for path in sorted(found - declared.keys()):
        issues.append(f'{path}: shipped file missing provenance record')
    for path, record in declared.items():
        if path not in found:
            continue
        license_id = record.get('license')
        if license_id not in ('MIT', 'CC0'):
            issues.append(f'{path}: missing or unknown license')
        if record.get('redistribution') != 'permitted':
            issues.append(f'{path}: redistribution not confirmed permitted')
        url = record.get('source_url')
        if url is not None and (not isinstance(url, str) or urlparse(url).scheme not in ('http', 'https') or not urlparse(url).netloc):
            issues.append(f'{path}: invalid source URL')
        elif not url and not isinstance(record.get('source'), str):
            issues.append(f'{path}: source or source URL required')
        if not isinstance(record.get('origin'), str) or not record['origin'].strip():
            issues.append(f'{path}: origin required')
        digest = record.get('sha256')
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
            issues.append(f'{path}: missing or invalid SHA-256')
        elif hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
            issues.append(f'{path}: SHA-256 mismatch')
        if license_id == 'CC0' and not url:
            issues.append(f'{path}: CC0 source URL required')
        if license_id == 'CC0' and not record.get('processing'):
            issues.append(f'{path}: CC0 processing/source evidence required')
    return issues


def main():
    try:
        manifest = json.loads(MANIFEST.read_text())
        issues = validate(ROOT, manifest)
    except (OSError, ValueError, AttributeError) as exc:
        print(f'Asset provenance error: {exc}', file=sys.stderr)
        return 2
    for issue in issues:
        print(issue)
    print(f'Public asset provenance: {len(issues)} issue(s)')
    return bool(issues)


if __name__ == '__main__':
    sys.exit(main())
