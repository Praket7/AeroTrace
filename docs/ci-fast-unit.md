# Fast unit CI environment

The `fast-unit` job uses Python 3.11 and Node 24. It installs the pinned
Python test requirements from [`requirements-test.txt`](../requirements-test.txt),
runs `npm ci` and the provenance-checked public build, then runs the complete
Python and `tests/web/*.test.mjs` suites. The Python set includes the direct
test imports (NumPy, OpenCV headless and Pillow), pymavlink, and pymavlink's
XML, serial and CRC dependencies.

## Verification record

2027-01-01 (UTC):

- `npm ci` — passed (4 packages installed; no vulnerabilities reported).
- `npm run build` — passed; public asset provenance reported 0 issues.
- Python 3.11.15 macOS ARM64, fresh venv and pinned requirements — imports
  passed; `PYTHONPATH=tests python -m unittest discover -s tests -p
  'test_*.py'` passed 435 tests with 6 skips.
- Python 3.10.18 macOS ARM64, fresh venv and the same pins — imports passed;
  same unittest command passed 435 tests with 6 skips.
- `node --test tests/web/*.test.mjs` — passed all 21 tests.
- Linux x86_64 wheel availability was checked for every pinned package using
  pip's `manylinux_2_17_x86_64`, CPython 3.11 binary-only target. All seven
  wheels resolved and downloaded. This confirms compatible published wheels,
  but does not execute the test suite on Linux; the hosted GitHub Actions job
  remains the runtime verification for that platform.

The test output contains expected failure diagnostics from negative live
preflight fixtures and six existing skips. No tests were removed or bypassed.
