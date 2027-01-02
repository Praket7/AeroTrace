# Browser verification · 2027-01-02

This work block fixes the current tools-page browser paths and records the checks run on 2027-01-02.

## Hosted browser runner follow-up

- GitHub Actions run `53341685580` failed in the browser job at `npx playwright install --with-deps chromium`. The hosted `ubuntu-latest` image resolved to Ubuntu 26.04, which is not supported by the installed Playwright 1.58.2 native dependency installer.
- Pinned only the browser job in `.github/workflows/checks.yml` to `ubuntu-24.04`, a supported target for Playwright 1.58.2 native dependencies. Other jobs are unchanged.
- The hosted failure is recorded evidence; this runner pin has not yet been verified by a subsequent hosted run.

## Changes

- The advanced tools entrypoint now starts the observer module, so the observer scene and its measured frame-cost control work from `tools.html`.
- Native replay folder controls now live in the Replay timeline, where the import action can reach them in the current workspace.
- Replay view exposes its investigation and comparison panels, matching the stated replay workflow while the Analysis view remains available.
- Browser tests now use the current `tools.html` routes, replay controls, and visible panels. They retain native bundle hash verification, cancellation, frame decoding and seek ordering, clock mismatch checks, comparison values, observer geometry and transfer evidence, responsive entrypoint checks, and browser error checks.
- Updated source hashes in `scene/manifests/public-assets.json`; validation reports no provenance issues.

## Results

- `npm run build` — passed; public asset provenance reported 0 issues.
- `node --test --test-concurrency=1 tests/e2e/*.test.mjs` — passed, 5 tests, 0 failures. The run used `REPLAY_BROWSER_EXECUTABLE=/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` and `PERF_BROWSER_CHANNEL=chrome`.
- `node --test --test-concurrency=1 tests/*.test.mjs tests/web/*.test.mjs` — passed, 64 tests, 0 failures.
- The observer performance sample measured 30 frames: median 0.6 ms, p95 1.1 ms; 222 meshes, 5,824 vertices, 9,000 indices; courtyard JSON transfer 59,017 bytes. This is one browser sample, not a cross-device performance qualification.

## Limits

These checks qualify static browser entrypoints, synthetic fixture replay, native bundle import behavior using generated test data, and a synthetic observer workload. They do not establish a live PX4/Gazebo mission, real recorded flight replay, camera-to-policy lineage, physical validation, or broad performance behavior. No deployment or commit was performed.
