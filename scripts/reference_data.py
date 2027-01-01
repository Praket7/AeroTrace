#!/usr/bin/env python3
"""Validate and cache pinned reference assets without exposing partial files."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path


class ReferenceDataError(ValueError):
    pass


def load_manifest(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReferenceDataError(f"cannot read manifest: {exc}") from exc
    if data.get("schema_version") != 1 or not isinstance(data.get("assets"), list):
        raise ReferenceDataError("unsupported or malformed reference-data manifest")
    seen = set()
    for item in data["assets"]:
        required = ("id", "filename", "url", "sha256", "bytes", "attribution", "rights_status", "rights_note")
        if not isinstance(item, dict) or any(not item.get(key) for key in required):
            raise ReferenceDataError("asset is missing required provenance fields")
        if item["id"] in seen or Path(item["filename"]).name != item["filename"]:
            raise ReferenceDataError("duplicate id or unsafe asset filename")
        seen.add(item["id"])
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            raise ReferenceDataError(f"invalid SHA-256 for {item['id']}")
        if not isinstance(item["bytes"], int) or item["bytes"] <= 0:
            raise ReferenceDataError(f"invalid size for {item['id']}")
    return data


def verify(path, item):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    if size != item["bytes"]:
        raise ReferenceDataError(f"size mismatch for {item['id']}: expected {item['bytes']}, got {size}")
    if digest.hexdigest() != item["sha256"]:
        raise ReferenceDataError(f"SHA-256 mismatch for {item['id']}")


def cache_asset(item, cache_dir, opener=urllib.request.urlopen):
    destination = Path(cache_dir) / item["filename"]
    if destination.exists():
        verify(destination, item)
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{item['filename']}.", suffix=".part", dir=destination.parent)
    try:
        digest = hashlib.sha256()
        size = 0
        with os.fdopen(fd, "wb") as output, opener(item["url"], timeout=30) as response:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > item["bytes"]:
                    raise ReferenceDataError(f"download exceeds declared size for {item['id']}")
                output.write(chunk)
                digest.update(chunk)
            output.flush()
            os.fsync(output.fileno())
        if size != item["bytes"]:
            raise ReferenceDataError(f"size mismatch for {item['id']}: expected {item['bytes']}, got {size}")
        if digest.hexdigest() != item["sha256"]:
            raise ReferenceDataError(f"SHA-256 mismatch for {item['id']}")
        os.replace(temporary, destination)
        return destination
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", nargs="?", help="asset id; defaults to all assets")
    parser.add_argument("--manifest", default="reference-data/manifest.json")
    parser.add_argument("--cache-dir", default=os.environ.get("AEROTRACE_REFERENCE_CACHE", "../../reference-data"))
    args = parser.parse_args(argv)
    try:
        assets = load_manifest(args.manifest)["assets"]
        selected = [asset for asset in assets if args.asset is None or asset["id"] == args.asset]
        if not selected:
            raise ReferenceDataError(f"unknown asset: {args.asset}")
        for asset in selected:
            path = cache_asset(asset, args.cache_dir)
            print(f"verified {asset['id']}: {path} ({asset['bytes']} bytes; rights={asset['rights_status']})")
        return 0
    except (ReferenceDataError, OSError, TimeoutError) as exc:
        print(f"reference-data error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
