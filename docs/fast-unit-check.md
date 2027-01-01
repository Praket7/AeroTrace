# Reproducing fast-unit CI locally

From a clean checkout, install Node.js 24.19.0, Python 3.11, and make npm 11.17.0 available (`npm install --global npm@11.17.0`). These are the runtime versions used by `.github/workflows/checks.yml`; Python dependencies are pinned in `requirements-test.txt`. The check creates or reuses an ignored `.venv` and installs those dependencies there.

Run the same fast-unit sequence as CI, with an explicit public-asset provenance check:

```sh
./scripts/check-fast-unit.sh
```

If Python 3.11 is not named `python3`, select it with `PYTHON=/path/to/python3.11 ./scripts/check-fast-unit.sh`. The script checks pinned runtime versions before installing anything. `npm ci` installs the lockfile exactly; asset validation checks the public asset manifest; `npm run build` also performs the asset and public-privacy checks; then the script runs all discovered Python unit tests and all `tests/web/*.test.mjs` tests.

The script stops at the first failure. For an asset failure, inspect the reported path and license/provenance record in `scene/manifests/public-assets.json`; for install failures, check registry access and the selected Python environment; for build or test failures, preserve the first failing command and its output. Re-run the full script after fixing the cause. Browser, native-integration, and real-data jobs are conditional hosted jobs and are not part of fast-unit.

The latest hosted workflow run can be inspected with `gh run list --workflow checks.yml`; a successful run on another commit is not evidence for local uncommitted changes.
