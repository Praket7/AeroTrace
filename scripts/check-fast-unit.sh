#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo_root"

expected_node="$(node -p "require('./package.json').engines.node")"
expected_npm="$(node -p "require('./package.json').engines.npm")"
actual_node="$(node --version | sed 's/^v//')"
actual_npm="$(npm --version)"
python_bin="${PYTHON:-python3}"

if [[ "$actual_node" != "$expected_node" || "$actual_npm" != "$expected_npm" ]]; then
  printf 'Pinned runtime mismatch: expected Node %s and npm %s; found Node %s and npm %s.\n' \
    "$expected_node" "$expected_npm" "$actual_node" "$actual_npm" >&2
  exit 2
fi
if ! "$python_bin" -c 'import sys; assert sys.version_info[:2] == (3, 11), sys.version' 2>/dev/null; then
  printf 'Python 3.11 is required to mirror fast-unit CI; found %s. Set PYTHON=/path/to/python3.11.\n' \
    "$($python_bin --version 2>&1)" >&2
  exit 2
fi
"$python_bin" -m venv .venv
python_bin="$repo_root/.venv/bin/python"

printf '\n== npm ci ==\n'
npm ci
printf '\n== public asset provenance ==\n'
"$python_bin" scripts/validate_assets.py
printf '\n== public build ==\n'
npm run build
printf '\n== Python test requirements ==\n'
env -u PYTHONPATH "$python_bin" -m pip install --requirement requirements-test.txt
printf '\n== Python unit tests ==\n'
PYTHONPATH=tests "$python_bin" -m unittest discover -s tests -p 'test_*.py'
printf '\n== Web unit tests ==\n'
node --test tests/web/*.test.mjs
