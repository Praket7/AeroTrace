#!/usr/bin/env python3
"""Report or write a versioned run-manifest migration."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.run_manifest import ManifestError, migrate_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, help="write migrated JSON to a new path")
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        migrated, report = migrate_manifest(manifest)
        report["dry_run"] = args.output is None
        if args.output is not None:
            with args.output.open("x", encoding="utf-8") as output:
                output.write(json.dumps(migrated, indent=2, sort_keys=True) + "\n")
            report["output"] = str(args.output)
        print(json.dumps(report, indent=2, sort_keys=True))
    except (OSError, UnicodeError, json.JSONDecodeError, ManifestError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
