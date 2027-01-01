#!/usr/bin/env python3
"""Check the shipped visual asset inventory and its declared provenance."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/asset-provenance.json'
# These roots contain shipped visual assets; source code and JSON contracts are not assets.
ROOTS = ('scene', 'docs/visual-references')
EXTENSIONS = {'.obj', '.sdf', '.png', '.jpg', '.jpeg', '.webp', '.gltf', '.glb', '.mtl', '.dae', '.stl'}


def validate(root, manifest):
    issues = []
    found = {p.relative_to(root).as_posix() for base in ROOTS for p in (root / base).rglob('*')
             if p.is_file() and p.suffix.lower() in EXTENSIONS}
    records = manifest.get('assets', [])
    if not isinstance(records, list):
        return ['assets must be a list']
    seen = set()
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get('path'), str):
            issues.append('asset record missing path')
            continue
        path = record['path']
        if path in seen:
            issues.append(f'{path}: duplicate record')
        seen.add(path)
        if path not in found:
            issues.append(f'{path}: asset missing or outside inventory')
            continue
        url = record.get('source_url')
        if url is None:
            if record.get('origin') not in ('repository-generated', 'generated-concept') or not record.get('source_url_reason'):
                issues.append(f'{path}: missing source URL or applicable explanation')
        elif not isinstance(url, str) or urlparse(url).scheme not in ('http', 'https') or not urlparse(url).netloc:
            issues.append(f'{path}: invalid source URL')
        if record.get('license') != 'MIT':
            issues.append(f'{path}: missing or unapproved license')
        if record.get('redistribution') != 'permitted':
            issues.append(f'{path}: redistribution not confirmed permitted')
        if not isinstance(record.get('units'), str) or not record['units'].strip():
            issues.append(f'{path}: missing units')
        digest = record.get('sha256')
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
            issues.append(f'{path}: missing or invalid SHA-256')
        elif hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
            issues.append(f'{path}: SHA-256 mismatch')
        if record.get('origin') == 'external':
            for field in ('author', 'retrieval_date', 'original_file_hash', 'modifications'):
                if not record.get(field):
                    issues.append(f'{path}: missing {field}')
    for path in sorted(found - seen):
        issues.append(f'{path}: missing provenance record')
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
    print(f'Asset provenance: {len(issues)} issue(s)')
    return bool(issues)


if __name__ == '__main__':
    sys.exit(main())
