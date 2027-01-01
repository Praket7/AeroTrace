#!/usr/bin/env python3
"""Report local Python, JavaScript, decoder, and native-tool availability."""

import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = json.loads((ROOT / "environment.json").read_text())
PACKAGE = json.loads((ROOT / "package.json").read_text())


def command_version(name, args):
    executable = shutil.which(name)
    if not executable:
        return None
    try:
        result = subprocess.run([executable, *args], text=True, capture_output=True,
                                timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return (result.stdout or result.stderr).strip().splitlines()[0]


def main():
    required_ok = True
    expected_python = ENVIRONMENT["python"]
    actual_python = platform.python_version()
    python_ok = actual_python == expected_python and sys.version_info.releaselevel == "final"
    print(f"{'PASS' if python_ok else 'FAIL'} Python {actual_python}; expected {expected_python} (current interpreter)")
    required_ok &= python_ok

    for name, expected, args in (
        ("node", PACKAGE["engines"]["node"], ["--version"]),
        ("npm", PACKAGE["engines"]["npm"], ["--version"]),
    ):
        version = command_version(name, args)
        normalized = version.lstrip("v") if version else None
        ok = normalized == expected
        print(f"{'PASS' if ok else 'FAIL'} {name}: {normalized or 'unavailable'}; expected {expected}")
        required_ok &= ok

    for module, label in (("pyulog", "ULog decoder"), ("cv2", "OpenCV camera decoder"),
                          ("PIL", "Pillow image decoder")):
        try:
            available = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            available = False
        print(f"{'INFO' if available else 'OPTIONAL'} {label}: {'available' if available else 'not installed'}")

    for name, args in (("git", ["--version"]), ("make", ["--version"]),
                       ("cmake", ["--version"]), ("ninja", ["--version"]),
                       ("clang", ["--version"]), ("gz", ["sim", "--versions"])):
        version = command_version(name, args)
        print(f"{'INFO' if version else 'OPTIONAL'} native tool {name}: {version or 'not installed'}")

    print("Core local setup requires the pinned Python, Node, and npm versions. Decoder and native-tool entries are optional for the synthetic browser workflow.")
    return 0 if required_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
