# First-release readiness (AT-100)

## Final acceptance and prioritized backlog (AT-200, partial; 2027-01-01)

**Decision: not release ready.** Section 35 P0-01 through P0-10 are all
open. Repository component tests are useful implementation evidence, but they
do not substitute for native execution, rendered visual review, a recorded
mission, or public-demo acceptance. No native, browser-rendered, visual, or
physical validation is claimed here.

### Current focused checks

Commands run in this checkout:

| Command | Result | Scope |
|---|---|---|
| `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q tests.test_preflight tests.test_scene tests.test_connection_lifecycle tests.test_marker_detector tests.test_recording_lifecycle tests.test_replay_state tests.test_delay_queue tests.test_bundle tests.test_projection` | 73 passed | Synthetic/component coverage only; no simulator run. |
| `node --test tests/web/demo.test.mjs` | 3 passed | Demo fixture selection, provenance validation and walkthrough controls; no rendered browser review. |
| `npm run build` | Failed before build: asset validator reported four missing `node_modules/three` inputs (license, core, module and OrbitControls). | This checkout lacks installed dependency files. Build acceptance is unverified; no install was attempted. |

These checks exercise only a subset of P0-09's requested core logic and are
not an all-P0 pass. The earlier AT-183 note records 27 asset provenance
findings; the current build stopped earlier with four missing dependency
inputs, so that finding count was not re-established in this run.

### P0 acceptance status

| ID | Status and evidence | Remaining acceptance evidence |
|---|---|---|
| P0-01 | **Open.** Setup and preflight component checks exist; see [clean-installation evidence](clean-installation.md) and the AT-130 native attempt below. | On a supported pinned PX4/Gazebo host, complete clean setup, capture successful launch and native camera plus telemetry samples. |
| P0-02 | **Open.** Scene authoring and geometry/material tests exist; see [courtyard](courtyard.md) and [visual reference review](visual-reference-review.md). | Capture sensor images and observer screenshots at supported distances, then review composition, scale, materials and motion. No rendered capture was reviewed for this report. |
| P0-03 | **Open.** Lifecycle, frame identity and policy-camera fixture checks exist; see [policy camera panel](policy-camera-panel.md). | Demonstrate live observer and the exact delivered policy stream with IDs, simulation timestamps and stale/disconnected behavior. |
| P0-04 | **Open.** Marker/controller component checks exist; see [native mission attempt](native-mission-at-130.md). | Connect controller to simulated vehicle, preserve a mission recording with inputs, outputs, state and outcome, including failure if it does not complete. |
| P0-05 | **Open.** Recording lifecycle and manifest component checks exist. | Produce one native run whose manifest resolves raw/delivered frame references, actions, poses, configuration, events and timestamp domains. |
| P0-06 | **Open.** Synthetic replay index/state and bundle replay checks exist. | Replay a recorded run and show camera, trajectory and telemetry moving on one cursor, including missing-data states. |
| P0-07 | **Open.** Delay queue and experiment/report component checks exist. | Execute matched baseline and delayed missions; retain applied delay, seed, configuration and both outcomes. |
| P0-08 | **Open.** Synthetic bundle validation and fresh-process replay checks exist. | Export a bundle from an accepted run and independently replay it in a second local process without a simulator. |
| P0-09 | **Partial implementation evidence; acceptance open.** This report's 73 focused Python tests include preflight, scene, lifecycle, marker, recording, replay, delay, bundle and projection modules; 3 demo tests passed. Existing tests cover additional clock mapping, transforms and metrics. | Run documented core suites against the final candidate and include run-specific source coverage/uncertainties. Synthetic fixtures do not validate sensor timing, provenance truth or physical fidelity. |
| P0-10 | **Open.** Demo loader and asset-provenance checks exist; see [public demo bundle](public-demo-bundle.md) and [release provenance audit](release-provenance-audit.md). | Resolve public asset rights/provenance findings, supply a rights-cleared labeled recording, build and inspect the public artifact, verify setup/license notes, then publish. Current `npm run build` is blocked by missing dependency inputs. |

### Prioritized actionable backlog

1. **P0 unblocker — restore reproducible build inputs.** Run the lockfile
   install in a clean checkout, rerun asset validation and `npm run build`,
   resolve every reported provenance/rights issue, and record the resulting
   artifact digest. Acceptance: clean install and build pass with zero
   provenance findings. The present run only established four missing Three.js
   files; the prior AT-183 audit's 27 findings still need fresh confirmation.
2. **P0 native gate — validate the supported PX4/Gazebo profile.** Use the
   documented supported host and pinned manifest; capture launch logs, camera
   frames and telemetry with timestamps and units. If the launch gate fails,
   record the concrete failure and revise scope as PRD §27 directs.
3. **P0 visual gate — review actual scene output.** Capture sensor and observer
   views at each supported camera distance; record reviewer disposition and
   defects. Do not infer visual acceptance from geometry tests or concept
   references.
4. **P0 end-to-end mission and evidence path.** Wire the baseline controller,
   record the mission and all required frame/action/pose/config/event links,
   then validate synchronized replay and a matched input-delay comparison.
   Retain failures and label clock domains and data provenance.
5. **P0 bundle and public demo.** Export and independently replay the accepted
   run bundle; build a public-safe prerecorded demo from cleared inputs, inspect
   it in a browser, and publish only after rights, setup and limitation notes
   are present.
6. **P1 after P0:** implement the PRD §36 frame provenance inspector (4–8 h),
   then sensor/observer overlay with coordinate test (4–8 h), repeatable
   scenario presets (4–8 h), failure bookmarks (3–6 h), camera calibration
   import (5–10 h), flight-envelope warnings (3–6 h), and batch experiment
   runner (6–12 h). These are incremental estimates, not commitments; prioritize
   by acceptance risk and user value after first-release evidence exists.

The operations plan identifies AT-200 as “Final acceptance and backlog” but
contains no separately supplied queue ordering for this task in the checkout.
The P1 ordering above therefore follows dependencies in the P0 contract and
the candidate packages in PRD §36. The 47–102 hour range in PRD §34 remains an
informal planning range, not measured work or a delivery promise.

## Setup and README reconciliation (AT-199, partial; 2027-01-01)

Aligned README setup wording with the separate Python 3.10.18 PX4
compatibility profile and Python 3.11 fast-unit CI profile, and documented the
local `npm ci` / `npm run build` / static-server path as synthetic workstation
setup. At 2027-01-01 22:49 UTC, `python3 scripts/diagnose_install.py` passed
for Python 3.10.18, Node 24.19.0 and npm 11.17.0; the synthetic preflight
fixture passed; `npm ci --ignore-scripts --no-audit --no-fund --cache
/tmp/aerotrace-at199-npm` succeeded; `npm run build` passed with zero asset
provenance findings; and `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_setup_recipe` passed both tests. Details are in
[clean-installation evidence](clean-installation.md#current-checkout-reconciliation-at-199-2027-01-01).

This was not a supported macOS 15 PX4/Gazebo setup or live launch. It did not
verify browser rendering, live sensor/policy delivery, synchronized recorded
replay, a controlled perturbation, hosted deployment, or physical behavior.
The PRD section 35 P0 gates remain open; local synthetic build success is not
release acceptance.

## CI acceptance repair (REPAIR-CI-ACCEPT; 2027-01-01)

Validated the current workflow locally with Node `v24.19.0` / npm `11.17.0`
and CPython `3.11.15`. `npm ci --no-audit --no-fund` installed the lockfile
successfully. `npm run build && node --test tests/web/*.test.mjs` passed after
refreshing the three generated scene digests in
`scene/manifests/public-assets.json`; all 21 web tests passed. The complete
`tests/test_*.py` discovery passed all 436 tests (6 skipped) after updating
the scenario output digest and synchronizing the loopback UDP zero-timeout
test on socket readability. Both scene manifest checks and
`tests.test_scene` passed (21 tests). `git diff --check` passed.

Hosted evidence is still pending for these local repairs. The pushed commit
`8569c34899414f7db0f57fab12455c3bf374a5f5` has run
[53206630016](https://github.com/Praket7/AeroTrace/actions/runs/53206630016):
`fast-unit` failed at `npm run build` because the same three scene digests
were stale, and `scene-determinism (ubuntu-latest)` passed. At the last query,
`scene-determinism (macos-latest)` remained queued; `browser`, `real-data`,
and `native-integration` were explicitly skipped by their disabled opt-in
conditions. This run does not include the uncommitted local repairs and cannot
establish hosted green status for them. Recheck the complete workflow after the
reviewed repair is pushed; do not treat local success as a hosted pass.

## Performance regression review (AT-198, partial; 2027-01-01)

Compared the capped replay index with the AT-170 baseline on the available
Apple Silicon MacBook Air host. Traced peak memory remains 19.27 MiB versus
19.3 MiB recorded; two current p95 seek runs were 0.0095 and 0.0163 ms versus
0.0067 ms recorded, with too little baseline repetition to attribute this small
absolute variation to a regression. Scene validation and generation timings
and their limits are in [performance regression review](performance-regression-review.md);
the browser JSON output remains 43,491 bytes, matching AT-160. There is no
comparable scene runtime baseline. No ULog file or `pyulog` installation is
available, so importer performance was not measured. No code change was
justified; target browser/Gazebo profiling and importer comparison remain open.

## Reproducible release candidate (AT-196, partial; 2027-01-01)

Built the static synthetic workstation from a fresh npm install using the
declared Node `24.19.0` and npm `11.17.0` toolchain. Direct dependencies are
`three@0.180.0` and `playwright@1.58.2`; `package-lock.json` pins the complete
tree. `npm ci` is the lockfile-based clean install intended for automated and
deployment environments ([npm documentation](https://docs.npmjs.com/cli/v11/commands/npm-ci/)).

Commands and results:

- `npm ci --ignore-scripts --no-audit --no-fund --cache /tmp/aerotrace-at196-npm` — installed 4 packages successfully.
- `node --test tests/web/build-manifest.test.mjs` — 1 passed, 0 failed.
- `npm run build` — passed; asset provenance reported 0 issues.
- Rebuilt with `npm run build` and compared every file under `dist/public` — identical; 55 files total, 54 inventoried payload files.
- Verified each manifest SHA-256 against its payload — all matched.

Candidate `0.1.0` toolchain: Node `v24.19.0`, npm `11.17.0`. The artifact
manifest is `dist/public/build-manifest.json`, SHA-256
`13de7f1659757f8642acadeea106a282e296a7fb104aa7cb26c17844a86e5198`.
The manifest records sorted payload paths, byte lengths and SHA-256 hashes;
hashes identify bytes and do not authenticate provenance or the build host.

This is a reproducible static build, not a completed first release. P0-01
through P0-10 in PRD section 35 have not been demonstrated as a set: the
workstation uses synthetic fixture playback, and this run did not validate a
PX4/Gazebo launch, sensor/policy input, recorded time-aligned replay, controlled
perturbation, public recorded demo, browser rendering, or hosted deployment.
Those acceptance gates remain open. The produced candidate is available in the
local ignored `dist/public` directory and is not committed as an artifact.

## Marker regression corpus (AT-189, partial; 2027-01-01)

Added seven deterministic, hand-authored pixel cases to `tests/test_marker_detector.py::regression_corpus`: complete and partial markers, empty frame, padded/translated RGB, mono8, image-edge clipping and a saturated-color decoy. The cases assert expected detections or misses, including the clipped-marker limitation. They are original synthetic bytes with no external asset source or private data. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_marker_detector` passed 5 tests (the corpus test iterates all seven cases). This is a compact software regression set, not representative camera evidence or statistical calibration; no Gazebo, recorded or physical imagery was evaluated.

## CI check partitions (AT-188, 2027-01-01)

`.github/workflows/checks.yml` separates checks by runtime and evidence source. The `fast-unit` job runs Python unit tests and Node web tests that do not require generated `dist/public`. The build-dependent `public-build` web test is excluded because the current asset provenance gate intentionally blocks public artifact creation (see AT-183). The opt-in `browser` job requires repository variable `AEROTRACE_BROWSER_RUNNER=enabled`; it builds the public fixture and runs Playwright end-to-end tests with Chromium. It is skipped by default because no validated public artifact can currently be built. The opt-in `real-data` job runs the pinned ULog oracle on a self-hosted runner labeled `aerotrace-data`, only when repository variable `AEROTRACE_REAL_DATA_ORACLE` is `enabled`; configure `AEROTRACE_ULOG_ORACLE_PATH` to a permitted local copy matching `reference-data/manifest.json`. When disabled, GitHub reports this job skipped because no externally supplied oracle recording is available by default. The opt-in `native-integration` job requires repository variable `AEROTRACE_NATIVE_RUNNER=enabled`, a self-hosted runner labeled `aerotrace-native`, and `AEROTRACE_PX4_DIR`; it runs `scripts/preflight.py --live`. It is skipped by default because this checkout does not supply a supported PX4/Gazebo host or live data.

These partitions reflect PRD section 23's separation of sensor, observer and combined profiling, section 26's distinction between static, motion and camera checks, and section 35's requirement to exercise core logic while preserving separate simulator and recorded-run evidence. A fixture passing does not satisfy a real-data or native acceptance gate. GitHub Actions conditional jobs use workflow expressions as documented in the [official workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

Local focused verification at 2027-01-01 20:05 UTC: `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'` ran 389 tests (5 skipped), with 387 passing, one failure in `test_scenario_preset` (generated `scene.sdf` hashes differ), and one error in `test_service_yard` (invalid Gazebo validation camera). `node --test` on the nine fast web files passed 20 tests. The full web glob passed 20 and failed `public-build.test.mjs` because `dist/public/web/studio.mjs` was absent. The public build was not run because its existing provenance gate is known to reject 27 findings; this dependency is kept out of fast checks and browser checks are opt-in until an artifact can be built. These pre-existing failures mean the Python CI job currently reports failure and need separate fixes.

## Deployment reproducibility (AT-186, partial; 2027-01-01)

Pinned release `0.1.0`, Node `24.19.0`, npm `11.17.0` and exact direct npm
dependency versions. Successful builds emit a deterministic schema-v1 manifest
with toolchain, release, file sizes and SHA-256 inventory. `npm ci
--ignore-scripts --no-audit --no-fund --cache /tmp/aerotrace-at186-npm`
succeeded; `node --test tests/web/build-manifest.test.mjs` passed (1 test).
`npm run build` remains blocked before artifact creation by 27 existing asset
provenance findings. No deployment artifact or hosted deployment was verified.
Details and the full finding categories are in
[static public build](public-build.md#at-186-deployment-reproducibility-2027-01-01).

## Public demo onboarding (AT-185, partial; 2027-01-01)

Added a three-step in-page path from opening the public synthetic demo, through
the perturbed fixture's labeled timeout, to replaying exact position samples.
The comparison and replay controls remain usable as before. Native links,
labels, range controls and a polite live position update support keyboard use;
the page also provides a skip-onboarding link. `node --test
tests/web/demo.test.mjs` passed 3 tests, including anchor-target/order,
accessible-control markup and focus-indicator assertions. These are source-level
checks, not browser keyboard traversal or screen-reader validation. All run
data and the timeout are hand-authored synthetic fixtures; no policy failure was
recorded, and the illustrative camera is not policy evidence. Browser replay,
recorded bundle ingestion, and real or live policy behavior remain unverified.

## Public bundle privacy scan (AT-184, partial; 2027-01-01)

Added a distributable-tree scan to the static build for credential-like
assignments, private local path patterns, global/GPS coordinate fields,
selected identifying metadata keys and readable GPS EXIF strings. Deliberately
sensitive nested fixtures exercise each category; a synthetic local-NED fixture
passes. `node --test tests/web/public-privacy.test.mjs` passed 2 tests. The scan
is heuristic text inspection and cannot establish absence of unknown aliases,
identity embedded in prose, encoded values or opaque binary metadata. `npm run
build` remains blocked before artifact creation by 27 existing provenance
findings; no real public bundle was scanned. See [public build privacy scan](public-build.md#public-privacy-scan-at-184-partial-2027-01-01).

## Versioned experiment reproduction (AT-179, partial; 2027-01-01)

Added `scripts/reproduce_experiment.py` for version 1 manifests that pin relative input files by SHA-256, declare an argument-vector command, seed and fixed configuration, and produce a source/input/configuration/output provenance record. Reproduction command: `python3 scripts/reproduce_experiment.py fixtures/experiment-reproduction/v1/experiment.json --output /tmp/aerotrace-reproduction-v1`. `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_experiment_reproduction tests.test_experiment_manifest` passed 5 focused synthetic checks for pin tampering, version rejection, deterministic configuration export and output digests. The documented CLI also completed with exit code 0 and recorded source, input, configuration and output digests. No simulator adapter was run; the runner does not pin host dependencies or undeclared environment, and the checksums do not authenticate source claims or establish runtime determinism. P0-07 remains open. See [experiment reproduction](experiment-reproduction.md).

## Experiment report plots (AT-177, partial; 2027-01-01)

Added paired baseline/treatment SVG plots for caller-supplied trajectory error (m), policy latency (ms), and mission outcome. Each plotted point links to its declared run evidence URL or local evidence anchor. Missing measurements remain unplotted; no interpolation or outcome inference is performed. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_experiment_report` passed 4 focused tests, covering deterministic single-run export, corrupted bundle rejection, paired point links/missing values, and rejection of unsafe evidence links without output. Inputs are hand-authored test data. The paired path does not derive metrics from verified bundles or verify evidence contents/pair comparability, so no recorded pair or P0-07 acceptance is established. See [experiment report](experiment-report.md).

# Investigation bookmarks (AT-169, partial; 2027-01-01)

Added local timestamped notes/bookmarks at the exact synthetic investigation cursor, stable IDs, explicit fixture provenance, schema-versioned JSON import/export, and privacy filtering through a strict field allowlist. `node tests/web/investigation-bookmarks.test.mjs`, `node tests/web/investigation.test.mjs`, and `node tests/browser/playback.mjs` passed. The tests use in-memory storage and do not exercise rendered browser persistence, download or file-picker behavior. Bookmarks remain local to the browser site unless exported; they do not annotate recorded runs. Details and primary sources: [investigation bookmarks](investigation-bookmarks.md).

# Browser responsive validation (AT-167, partial; 2027-01-01)

Constrained the desktop studio grid to the viewport and made the scene tree
content and inspector scroll independently. `node
tests/browser/responsive-grid.mjs` passed static CSS assertions for the desktop
track, shell height, scroll areas and narrow layout rule. A real-browser attempt
at 1600 × 1000 and 390 × 844 used the installed Google Chrome executable via
Playwright, but Chrome exited with SIGABRT at launch; no screenshot or rendered
canvas measurement was produced. The pinned `three` package is also missing
from `node_modules` (`build-public.mjs` fails looking for
`node_modules/three/build/three.module.js`), preventing observer initialization.
Rendered desktop and narrow layout, screenshot review, and a nonzero bounded
WebGL canvas remain unverified. See [workstation shell](workstation-shell.md).

## Browser accessibility and alignment states (AT-166, partial; 2027-01-01)

The workstation now gives keyboard focus a 3 px high-lightness outline with offset on buttons, selects, inputs, summaries, links and the preview canvas. The low-contrast scene tree count text was raised from `#89989d` to `#aab7bb`; the Investigation alignment message is a polite status region. Browser assertions were added for the named seek slider, status role, visible focus treatment, fresh alignment, missing mapping, stale age and reset-boundary reason. This covers the requested synthetic UI states only. These changes follow the keyboard focus, status and contrast criteria in [WCAG 2.2](https://www.w3.org/TR/WCAG22/), and do not establish a complete WCAG conformance audit.

Evidence: `npm ci --ignore-scripts --cache /tmp/aerotrace-at166-npm` installed the lockfile dependencies; `npm run build` passed. Playwright Chromium was installed in `/tmp/aerotrace-at166-browsers`, but `PLAYWRIGHT_BROWSERS_PATH=/tmp/aerotrace-at166-browsers node --test tests/e2e/replay.test.mjs` could not launch it: Chromium exited with SIGTRAP after `FATAL: ... MachPortRendezvousServer ... Permission denied (1100)`. Therefore the browser assertions did not execute and no screenshot was captured; the test's intended screenshot output is `test-results/replay/alignment-states.png`. Focused Node assertions remain useful for fixture formatting but are not browser evidence. The local investigation test also exposed an obsolete `{cursor: ...}` test shape; it now uses the implementation's `{cursorMs: ...}` API. No screen-reader, keyboard-only human review, browser accessibility-tree audit, full contrast audit or recorded/live data validation was performed. Next run the Playwright test in an environment where Chromium can launch, retain the alignment-state screenshot, and review keyboard traversal and computed contrast across the workstation.

## Multi-run comparison UI (AT-165, partial; 2027-01-01)

Extended the synthetic run-comparison panel with per-run elapsed-simulation clocks and slider bounds derived from each run's last sample. The fixture durations are unequal (3 s and 2 s); exact missing samples remain visible as unavailable, with no interpolation. Reviewers can select shared elapsed time from each run's declared start or independent cursors. Shared selection uses the same elapsed offset, not a validated cross-run clock mapping. A configuration-key mismatch or missing key is called out as unsuitable for causal comparison. Metrics retain their declared inclusive 0–3 s window and report available finite samples only.

Evidence: `node --test tests/web/comparison.test.mjs` passed 5 focused tests for unequal duration, missing samples, independent/shared cursor behavior, metrics and incompatible configurations. The data is hand-authored synthetic fixture data; no recorded pair, browser screenshot, cross-clock mapping or experiment result was supplied. This UI does not establish P0-07 matched-run evidence. The alignment states follow [PRD section 37.3](PRD.md#373-analysis-workstation); the release behavior remains limited by the absent recorded run inputs.

## Replay timeline integration (AT-161, partial; 2027-01-01)

The browser playback timeline now accepts preloaded camera, telemetry and policy sample arrays on one simulation-time cursor, with per-stream freshness, missing markers and reset segments. `onViews` lets the consuming panels render the selected recorded payloads. Focused constructed-data checks passed for seeks before/after reset, stale gaps and absent streams (`node tests/browser/timeline.mjs`); playback controls passed (`node tests/browser/playback.mjs`). See [recorded replay timeline](replay-timeline.md).

This checkout has no verified common simulation-time mapping in the recorder output: camera events retain source clock/time, policy events retain UTC, and telemetry events retain their source fields. The normal browser page therefore remains on a synthetic fixture, and no real recorded camera, telemetry or policy payload was played through the integration. P0-06 remains open pending clock mapping, run artifact loading, actual panel binding and recorded-run evidence. This increment does not imply native or physical validation.

## Replay source distinction (AT-163, partial; 2027-01-01)

The workstation header identifies its displayed workspace as a synthetic fixture, and navigation says “Simulation preview” instead of “Live simulation.” Playback provenance is fixed when mounted: fixture playback remains synthetic through seeking and transport changes, while stream-backed playback requires an explicit `recorded` source. `live` is rejected as a playback source; live native capture remains a separate session view, and local ULog import remains explicitly recorded. Navigation or the presence of a stream object cannot silently upgrade fixture data to recorded or live data.

Evidence: `node tests/browser/playback.mjs` passed playback and provenance assertions, including rejection of stream data without recorded provenance and rejection of a live playback label. A browser regression now checks that navigating to Logs preserves the synthetic workspace and playback labels, but `node --test tests/e2e/replay.test.mjs` could not launch because the Playwright Chromium headless-shell executable is absent. No recorded-run bundle is wired into the browser timeline, and no live native session was run. P0-06 remains open. The source categories follow PRD sections 21 and 35; live capture and ULog behavior are documented in the official [PX4 simulation guide](https://docs.px4.io/main/en/simulation) and [ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format).

## Observer performance budget (AT-160, partial; 2027-01-01)

Added a reproducible Playwright benchmark at `tests/e2e/observer-performance.test.mjs`; it records 30 synchronized observer render samples after five warm-ups, median/p95 wall time, viewport/pixel ratio, Three.js renderer counters, scene mesh/vertex/index totals, and resource transfer/decoded bytes. Usage and interpretation are in [observer performance](observer-performance.md). Static source inspection found a 43,491-byte scene JSON with 154 authored objects and a 10,539-byte swatch PNG. These do not establish rendered geometry totals or transferred bytes.

The focused browser test could not run: Playwright Chromium is not installed, installed Chrome headless aborted with SIGABRT, and `node_modules/three` is absent. Thus no browser frame times, runtime geometry counts, or transfer sizes have been measured, and no numeric performance budget is accepted. Install dependencies and a working browser, then collect repeated runs on target hardware before setting thresholds. `WebGLRenderingContext.finish()` forces queued commands to complete and can slow the render loop ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/finish)); `renderer.info` provides renderer counters ([Three.js](https://threejs.org/docs/pages/WebGLRenderer.html)). This synthetic observer measurement path does not establish native Gazebo, recorded-run or physical performance.

## Visual reference review (AT-159, partial; 2027-01-01)

Added `scripts/review_visual_references.py` to create side-by-side HTML comparisons for the five authored courtyard reference views and expected section 37.2 concept image. Missing captures and missing expected input are explicit; the page states that no visual approval is inferred. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_visual_reference_review` passed 2 focused tests using byte fixtures. There were no simulator or browser captures to review, so actual composition, full-resolution appearance, motion stability and observer-versus-policy agreement remain unassessed. Workflow and limitations: [visual reference review](visual-reference-review.md). The visual acceptance gate remains open pending real captures and human review.

## Renderer comparison capture (AT-158, partial; 2027-01-01)

Documented the available matched-view contract and current capture blockers in [renderer comparison](renderer-comparison.md). The candidate camera settings are 1280 × 720, 60° vertical FOV, 0.1 m near clip and 150 m far clip over the five shared authored eye/target views. The daylight preset records the same intended light direction but explicitly retains different, uncalibrated Gazebo/browser intensity, exposure and shadow behavior. At 18:28 UTC, `gz topic -l` returned no topics; the project-local `three` dependency did not resolve. No native or browser image was captured, so no renderer difference is measured. `tests.test_renderer_comparison` only verifies declared metadata and known hand-authored RGB byte differences (including a synthetic 25 ns offset). The rendered behavior of both backends remains unverified, and the PRD renderer-comparison gate remains open.

## Seeded scene variation (AT-157, partial; 2027-01-01)

Added `seeded_variant(data, seed)` to `scripts/build_scene.py`. The versioned `courtyard-variation-v1` algorithm accepts signed 64-bit integer seeds and applies independently generated XY offsets bounded to ±0.25 m to decorative objects. Collision objects and material-region geometry stay fixed. Every result passes the existing world-bound and authoring clearance-fixture checks; a variant that intersects that fixture is rejected. The variant record carries the seed, exact offsets, an SHA-256 over canonical asset provenance records, and an SHA-256 over the canonical generated scene input. Browser exports preserve that record. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_scene` passed 20 tests, including same-seed replay, different-seed variation, offset bounds, stable hashes, invalid seed rejection and invalid clearance rejection.

This is reproducible authoring-layout variation only. The asset digest identifies manifest provenance records, not external dependencies or file bytes; the source scene's procedural box geometry has no separate asset files. The ±0.25 m XY bound is an implementation choice, not a vehicle clearance certification. The fixture is an authoring-only axis-aligned region and does not establish a safe flight envelope. No Gazebo/browser rendering, visual quality, flight, or physical validation was run. Python documents deterministic pseudo-random generation and SHA-256 digest support ([`random`](https://docs.python.org/3/library/random.html), [`hashlib`](https://docs.python.org/3/library/hashlib.html)); this implementation pins a versioned algorithm label but does not promise identical PRNG output across future algorithm revisions. Next: use recorded clearance requirements and run matched rendered scene comparisons before relying on variation for experiments.

## Camera motion artifacts (AT-155, partial; 2027-01-01)

Added `scripts/motion_capture.py` to pair sequential frame files with the existing deterministic 30 Hz observer path, preserve copied bytes with SHA-256 digests, and report supplied capture timestamp intervals against the nominal cadence. Rolling-shutter readout and exposure remain explicitly unsupported because no such metadata is accepted. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_motion_path tests.test_motion_capture` passed 4 focused tests for path repeatability, frame association, timing deviations, missing-effect labels and timestamp rejection. The checks use byte fixtures and synthetic timestamps; no renderer frames, real capture clock, visual review, exposure behavior or rolling-shutter behavior were tested. Gazebo sensor setup reference: [Sensors](https://gazebosim.org/docs/harmonic/sensors/). Existing P0-03/P0-05 camera integration gates remain open.

## Sensor camera calibration projection (AT-154, partial; 2027-01-01)

`project_calibrated_points` now applies configured `fx`, `fy`, `cx`, `cy`, image resolution, and five `opencv_brown_conrady_5` coefficients; a supplied image size must match the calibration. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_projection tests.test_calibration_import` passed 7 focused tests, including hand-derived analytical projection cases, zero-distortion parity, resolution mismatch rejection, and imported source digest/provenance preservation. The analytical values follow the published [OpenCV camera model](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html), without using OpenCV to generate expected results. Calibration inputs are synthetic; the schema has no uncertainty fields, and no measured camera, Gazebo projection, uncertainty estimate, or physical calibration was validated. The existing P0-09 row remains open for end-to-end camera and run-specific uncertainty evidence.

## Scene lighting preset export (AT-153, partial; 2027-01-01)

The existing `daylight-v1` and direction-only `low-sun-v1` now generate browser scene exports as well as Gazebo SDF worlds. Their world-ENU light-travel vectors and independent renderer exposure assumptions are recorded in [scene lighting presets](daylight-preset.md). `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_scene` passed 16 tests, `node tests/browser/observer-scene.mjs` passed browser scene construction and daylight light-direction assertions, and `python3 scripts/build_scene.py --check` passed. A Chrome screenshot attempt aborted during Playwright launch; no native Gazebo render was captured. Renderer appearance, actual shadow behavior and exposure differences remain unmeasured. This is reproducibility/configuration evidence only, not visual calibration or physical validation.

## Independent bundle replay (AT-150, 2027-01-01)

Added `scripts/replay_bundle.py`, which verifies a bundle, indexes camera and telemetry samples with explicit nanosecond timestamps, and returns deterministic samples at or before each `--seek-ns` cursor. The CLI runs without a simulator. Updated the hand-authored fixture manifest to the current structured provenance shape and regenerated its inventory digests. At 2027-01-01 18:01 UTC, `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_bundle test_bundle_replay_process test_synthetic_bundle_fixture` passed 10 tests. The fresh-process test repeats the same cursor sequence in two independent processes and compares results, including a backward seek. All bundle contents are synthetic; they establish deterministic local bundle consumption only. No captured run, actual flight/simulator evidence, browser replay or exporter interoperability was tested. Checksum validation does not authenticate the bundle's origin. See [bundle integrity](bundle-integrity.md).

## Bundle corruption handling (AT-149, 2027-01-01)

`replay_bundle` retains verified artifacts and reports the exact telemetry path and line for truncated JSONL, or the path for missing and checksum-mismatched event bytes. Strict `import_bundle` still rejects corruption. `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q test_bundle` passed 8 tests. At the time of AT-149, the adjacent synthetic fixture failed before replay because its manifest had a string `provenance`; AT-150 updates that fixture to the current object schema and verifies replay in the following entry. Inputs were synthetic; no real bundle or browser replay was exercised. See [bundle integrity](bundle-integrity.md). Python JSON decoding and SHA-256 use the [standard library JSON](https://docs.python.org/3/library/json.html) and [hashlib](https://docs.python.org/3/library/hashlib.html).

## Run-manifest bundle compatibility (AT-148, 2027-01-01)

Added a versioned v1-to-v2 run-manifest migration and dry-run CLI report. Migration preserves all captured fields, changes only the schema marker, is idempotent, and rejects unknown future schema versions. The focused command `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q test_run_manifest test_bundle` passed; migration tests use synthetic manifests and include v1-to-v2, repeat migration and future-version rejection. No existing bundle is rewritten and bundle repacking must regenerate inventory hashes. This does not establish compatibility with unlisted historical schemas or provide missing historical policy metadata. Migration is implemented in Python using standard JSON/file APIs; see [Python json](https://docs.python.org/3/library/json.html) and [pathlib file opening](https://docs.python.org/3/library/pathlib.html#pathlib.Path.open).

## Recording recovery CLI (AT-146, 2027-01-01)

`scripts/recover_recording.py inspect RUN_DIR` reports lifecycle state, status marker, event-file presence and line count without changing the run. `recover RUN_DIR --output NEW_DIR --observed-utc TIMESTAMP` requires a new destination, copies the incomplete run, and marks only the copy interrupted; existing destinations, source/destination aliases and symlinks are refused. At 2027-01-01 17:49 UTC, `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q test_recover_recording test_recording_lifecycle test_run_manifest` passed 22 tests. Constructed recorder data verified read-only inspection, preservation of source database and event bytes, recovery of copied evidence, CLI command dispatch and refusal to reuse a destination. The CLI cannot establish that a writer has stopped; the operator must do so first. The tests are synthetic and do not establish filesystem crash durability or native SITL capture. Copy semantics follow [Python shutil.copytree](https://docs.python.org/3/library/shutil.html#shutil.copytree); lifecycle status durability limitations remain as described above.

## Native SITL run capture attempt (AT-145, 2027-01-01)

At 2027-01-01 17:10 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 scripts/preflight.py`
confirmed CPython 3.10.18 and Gazebo Harmonic `gz-sim` 8.16.0, but rejected
this macOS 27.3.1 arm64 host against the documented macOS 15 profile, reported
`ninja` unavailable, and found no supplied PX4 checkout. `gz topic -l` returned
no topics. Therefore no native SITL run was launched and no live camera,
telemetry, policy input/output, or run manifest was captured or verified.
The targeted fallback `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m
unittest -q test_recording_lifecycle test_run_manifest` passed 19 tests using
constructed inputs; this verifies recorder and manifest behavior only, not
live integration. P0-05 remains open: the current recorder methods are not
wired to live producers, delivered policy frames, or a mission runner. Repeat
capture on the pinned supported host with the pinned PX4 checkout and active
camera and telemetry topics, then verify all declared manifest artifacts and
timestamp domains.

## Run provenance and artifact integrity (AT-144, 2027-01-01)

Run manifests can include source identifiers and versions, effective configuration, and named file references with SHA-256 digests. `verify_run_manifest` resolves those references within the run directory and rejects missing, escaping or modified files. `LiveRecorder` now loops over short camera writes, verifies byte count and digest before event append, and replaces an invalid existing content-addressed artifact atomically. A worker-level `SystemExit` is allowed to escape after cleanup and queue accounting; the run remains incomplete. `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q test_run_manifest test_recording_lifecycle` passed 19 tests, including tampering, path escape, injected short writes, truncated existing artifacts and process-level exception handling. Tests use synthetic files and injected faults; they do not establish cryptographic authenticity, manifest protection, truth of recorded source/version claims, full transitive scene hashing, simulator integration or physical validation. The hash implementation uses Python's documented [hashlib SHA-256](https://docs.python.org/3/library/hashlib.html); file sync calls use [Python os.fsync](https://docs.python.org/3/library/os.html#os.fsync).

## Recording finalization atomicity (AT-142, 2027-01-01)

`LiveRecorder` retries short event writes, drains queued work after a writer failure, and does not complete a run after a write or sync error. Finalization publishes an atomic `finalizing` marker before committing lifecycle completion, then publishes `complete`; interrupted finalization remains recoverable and leaves a non-complete status marker. Camera artifact and status directory entries are synced where supported. `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_recording_lifecycle` passed 9 tests, covering event-file open failure, short writes, simulated ENOSPC, child-process interruption and crash during finalization/recovery. All inputs and faults are synthetic; no actual disk exhaustion, power loss, filesystem matrix, PX4/Gazebo run or replay was exercised. File and directory sync behavior is documented by [Python os](https://docs.python.org/3/library/os.html#os.fsync); transactional state is documented by [SQLite](https://www.sqlite.org/transactional.html). This is recorder crash-consistency evidence, not universal power-loss durability or P0-05 integration.

## Policy camera adapter (AT-132, 2027-01-01)

`aerotrace.policy_camera.to_policy_input` converts validated Gazebo image frames to the policy v1 packed RGB8 request and returns calibration and source lineage alongside it. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_policy_camera` passed three constructed-data tests for known RGB/BGR/mono patterns, padded rows, calibration association and mapped timestamp requirements. `gz` was installed, but `gz topic -l` returned no topics; no captured native frame was available. This does not establish live policy delivery or clock mapping. See [policy camera adapter](policy-camera-adapter.md).

## Policy decision trace explanation (AT-139, 2027-01-01)

The Investigation panel now renders each available decision's delivered-frame ID, confidence, start/end simulation times and reason. It checks the trace's source delivery against the paired delivered frame and flags invalid confidence, timing, or missing reason. No decision or trace at the exact cursor time is explicitly reported as unavailable. `node tests/web/investigation.test.mjs` passed, covering valid and mismatched links, unavailable trace, cursor rendering, and existing clock evidence states; `git diff --check` passed. The data remains a hand-authored synthetic fixture: it is not evidence of a recorded or live policy execution, and fixture confidence/reason values are illustrative. `node --test tests/web/public-build.test.mjs` could not run because the generated `dist/public` tree was absent; `npm run build` then identified missing `node_modules/three/build/three.module.js`. Public-build integration and real trace ingestion remain unverified. No external technical claims were added.

## Trusted local policy lifecycle and timing (AT-131, AT-136, 2027-01-01)

`PolicyProcess` adds single-flight background scheduling around the existing trusted local subprocess loader. It snapshots requests, exposes request IDs, discards superseded completions, and reports worker failures and timeout exceptions. Explicit `idle`, `running` and `recovering` states require a fresh request after timeout/error; timeout results carry no reusable command. Supersession requests executor cancellation when work has not started and discards any late completion. Optional monotonic timestamps record planned time, worker start/finish, scheduling delay and completion deadline misses; clock-read measurement overhead is also exposed. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_policy_process` passed 4 tests covering valid output, worker exception, repeated wall timeouts, late-result discard, recovery to a subsequent valid result and deterministic 55 ns delay/10 ns deadline overrun. Tests use synthetic local policy source, a delayed in-process test double and an injected clock; no model, simulator or real scheduler distribution was measured. This is not a security sandbox: no memory bound or guaranteed descendant-process termination is provided, and it is not connected to flight control. See [policy process lifecycle](policy-process.md).

## Policy comparison interface (AT-138, 2027-01-01)

Offline baseline/model comparison now declares policy kind, contract version and input capabilities, rejects incompatible descriptors, and records a digest of each complete input request to show shared lineage. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_learned_evaluation` passed 2 focused tests, including synthetic equal-input identity and rejection of mismatched contract versions and capabilities. This metadata does not enforce capabilities against trusted code. No real model, recorded flight or simulator comparison was performed. See [policy comparison interface](policy-comparison.md).

## Policy mission evaluation (AT-140, 2027-01-01)

Added a held-out baseline mission manifest evaluator for success/failure counts, rates among labeled outcomes, and outcome coverage. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_mission_evaluation` passed 3 tests over a synthetic contract fixture, including missing labels and invalid policy/split rejection. The repository has no real held-out baseline mission sequence with supported outcome labels; the existing open-loop fixture has no vehicle position or mission outcome. Therefore no real policy success, failure, or coverage metric is claimed. See [held-out baseline mission evaluation](policy-mission-evaluation.md).

Assessment as of 2027-01-01 13:00 UTC, against [PRD sections 12, 35 and 37](PRD.md#12-verification-and-acceptance). **The first release is not ready.** The checked-in examples and tests primarily exercise synthetic data, not a recorded or physically validated flight. A passing component test is supporting evidence, not acceptance of its end-to-end gate. No launch, mission, screenshot review or deployment was performed for this assessment. Earlier evidence is linked below with its own date and scope.

## End-to-end evidence audit (AT-195, partial; 2027-01-01)

Audited against PRD sections 27, 34 and 35. The P0 rows below distinguish
implemented surfaces and component checks from acceptance evidence. All ten
release gates remain open: no supported native launch, captured policy stream,
recorded controller mission, integrated synchronized replay, matched perturbation
outcomes, or rights-cleared published demo is evidenced here. Passing unit,
synthetic fixture, parser, and browser-source checks establish only the behavior
named by each check; they do not establish those end-to-end outcomes. P0-01 and
P0-02 have attempted native evidence, but the recorded host/toolchain failures
prevented a successful launch and sensor capture. P0-10's public build remains
blocked at the provenance gate.

| ID | Implementation surfaces present in this checkout | Evidence boundary |
|---|---|---|
| P0-01 | `scripts/preflight.py`, `scripts/build_native_manifest.py`, native setup docs | Preflight and manifest components are testable; AT-130 is a failed native setup attempt, not a launch. |
| P0-02 | `scripts/build_scene.py`, `scripts/validate_scene.py`, `scene/worlds/courtyard.sdf`, `web/reference-courtyard.mjs` | Scene generation, validation and browser material checks exist; no accepted native sensor capture or appearance review. |
| P0-03 | `aerotrace/connection_lifecycle.py`, `aerotrace/frame_identity.py`, `aerotrace/policy_camera.py`, observer web modules | Lifecycle, identity and fixture display checks exist; live observer-to-policy delivery is not demonstrated. |
| P0-04 | `aerotrace/marker_detector.py`, `aerotrace/visual_correction.py`, `aerotrace/sitl_visual_controller.py`, `scripts/run_native_mission.py` | Detector/controller proposal components have synthetic tests; no connected setpoint stream or recorded mission. |
| P0-05 | `aerotrace/frame_store.py`, `aerotrace/recording_lifecycle.py`, `aerotrace/run_manifest.py`, `scripts/record_native_streams.py` | Storage, lifecycle and manifest components have synthetic checks; no end-to-end native run resolves required artifacts and clock domains. |
| P0-06 | `aerotrace/replay_index.py`, `aerotrace/replay_state.py`, `aerotrace/bundle_replay.py`, observer replay modules | Synthetic seek/state checks exist; recorded camera, trajectory and telemetry are not integrated on a shared cursor. |
| P0-07 | `aerotrace/delay_queue.py`, `aerotrace/experiment_manifest.py`, `aerotrace/mission_comparison.py`, `scripts/experiment_report.py` | Delay/orchestration/statistics components are checked on constructed inputs; no adapter executed matched baseline and delayed missions. |
| P0-08 | `aerotrace/bundle.py`, `aerotrace/bundle_replay.py`, `scripts/replay_bundle.py`, `scripts/experiment_review_bundle.py` | Synthetic bundle validation and fresh-process replay exist; no exported real run has been independently replayed. |
| P0-09 | `aerotrace/projection.py`, `aerotrace/clock_mapping.py`, `aerotrace/trajectory_metrics.py`, `aerotrace/bundle.py` | Core math and corrupt-input checks exist; run-specific source coverage and uncertainty are unavailable. |
| P0-10 | `web/demo.mjs`, `scripts/build-public.mjs`, public asset provenance manifests | Demo loader and provenance checks exist; no rights-cleared recording, successful public artifact, or publication. |

Focused recheck for this audit: `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q tests.test_preflight tests.test_scene tests.test_connection_lifecycle tests.test_marker_detector tests.test_recording_lifecycle tests.test_replay_state tests.test_delay_queue tests.test_bundle tests.test_projection` passed 72 tests; `node --test tests/web/demo.test.mjs` passed 3 tests. These are component checks only; the prior native and build failures above were not repeated because their required host and cleared provenance inputs are unavailable.

## P0 acceptance trace

All ten items remain open; the evidence column identifies useful partial work and the missing acceptance evidence.

| ID | Tests and evidence available | Remaining acceptance evidence |
|---|---|---|
| P0-01 | `test_preflight.py`; [profile and setup](compatibility.md); [native attempt](native-integration-at-078.md); [AT-130 first mission attempt](native-mission-at-130.md). | AT-130 records macOS 27.3.1 (profile requires 15), missing Ninja and absent PX4 checkout; supervisor rejected the missing Makefile before launch. No native mission or sensor messages were produced. A supported clean launch and captured camera/telemetry samples remain required. |
| P0-02 | `test_scene.py`, `test_reference_views.py`, `test_texture_audit.py`, and `tests/web/reference-materials.test.mjs`; [courtyard](courtyard.md), [texture UV audit](texture-uv-audit.md), including AT-128 SDF camera fixture and parser check. AT-151 records CC0 Poly Haven map dimensions, file hashes and 2.09 m reference scale; AT-152 integrates PBR maps in browser observer planes with metric repeats and UV-axis unit checks. | The native world could not start on this host because Ogre2/OpenGL initialization crashed, and the live topic listing was empty. Gazebo does not use the maps. Actual sensor captures and observer screenshots at supported distances, reviewed for appearance, scale and motion, remain outstanding. Code and CPU mapping checks do not prove rendered appearance or texture stability. |
| P0-03 | `test_connection_lifecycle.py`, `test_frame_identity.py`, `tests/browser/policy-camera.mjs`; [camera panel](policy-camera-panel.md), [observer](observer-viewer.md). | Connect live observer and actual delivered policy stream; demonstrate frame IDs, simulation timestamps and stale/disconnected states using real messages. Fixture images are not policy input. |
| P0-04 | `test_marker_detector.py`, `test_visual_correction.py`, `test_sitl_visual_controller.py`, `test_mission_state.py`, `test_sitl_control.py`; [baseline fixture](baseline-mission.md), [marker detector](marker-detector.md), [visual correction](visual-correction.md), [SITL control](sitl-control.md). AT-133/134/135 synthetic evidence remains as recorded above. REPAIR-VISUAL-POLICY adds the explicit `--mission-phase visual_track` native option, retained PX4 quaternion attitude with monotonic arrival time, per-frame body-FRD to local-NED transforms, camera-linked decisions and transform/send evidence; focused fake-transport tests cover fresh transforms and attitude retention. | No native visual mission was run. The default camera scene has no validated tracking target, so a detector miss should produce zero horizontal proposal and cannot support a tracking-success claim. Stale attitude and camera/telemetry stream failures stop the mission; native failure behavior and actual recorded sends remain unverified. P0-04 stays open until a target-bearing scene and supported pinned SITL produce a recorded mission with inputs, outputs, state and outcome. |
| P0-05 | `test_frame_store.py`, `test_telemetry_stream.py`, `test_recording_lifecycle.py`, `test_run_manifest.py`, `test_sitl_clock_bridge.py`; [recording lifecycle](recording-lifecycle.md), [clock mapping](clock-mapping.md), [frame store](frame-store.md), [run manifest](run-manifest.md). AT-144 adds declared source/version and configuration metadata, confined file references and SHA-256 verification; focused 19-test run passed, including camera short writes and tampered/truncated files. | AT-143 adds a reproducible synthetic `LiveRecorder` write benchmark using its capacity-bounded FIFO and reports 640×480 RGB8 payload throughput, hardware and dropped frames. The measured 100-frame run wrote 100 and dropped 0 on macOS 27.3.1 arm64; focused benchmark and 9 lifecycle tests passed. This is a single local-filesystem synthetic run, not an end-to-end sensor or simulator result. Integrate capture, policy and recorder; verify a real run manifest resolves raw and delivered frames, actions, poses, configuration and events with timestamp domains and frames. The bridge capture seam is tested only with explicit constructed pairs; no PX4/Gazebo run or native clock-pair uncertainty was available. Integrity validation does not authenticate provenance or protect the manifest from replacement. |
| P0-06 | `test_replay_index.py`, `test_replay_state.py`, `tests/web/investigation.test.mjs`, `tests/web/investigation-bookmarks.test.mjs`; [browser test](replay-browser-test.md), [replay timeline](replay-timeline.md), [investigation bookmarks](investigation-bookmarks.md). AT-169's bookmark archive and investigation tests plus `node tests/browser/playback.mjs` pass schema round-trip, timestamp/privacy validation and synthetic seek regression. | Event filters and navigation operate on the fixture's shared simulation-time axis and native keyboard controls. Event data and bookmarks are still synthetic; actual browser keyboard traversal, persistence/download interaction, recorded event alignment, and synchronized recorded camera/trajectory/telemetry remain unverified. Current cursor does not drive all recorded views. |
| P0-07 | `test_delay_queue.py`, `test_experiment_manifest.py`, `test_frozen_comparison.py`, `test_mission_comparison.py`, `test_matched_sitl_runner.py`; [experiment manifest](closed-loop-experiment-manifest.md), [matched SITL runner](matched-sitl-runner.md), [delay queue](delay-queue.md). | AT-171 adds sequential orchestration with explicit shared seed and fixed-config digest, delayed-arm override, per-arm logs and fail-stop behavior; 4 focused tests pass. AT-172 adds synthetic jitter and saturation evidence: 5 delay-queue tests pass, measured delivery age is exposed separately from configured minimum, original capture timestamp is preserved, and insufficient retained history causes no early frame. AT-173 adds a diagnostic audit for scene, vehicle, policy, calibration and initial-condition mismatch plus missing calibration, outcome and artifact evidence; 3 focused experiment-manifest tests pass. AT-175 records monotonic adapter process duration, return/failure status, and explicit unavailable outcome/uncertainty fields; 4 focused runner tests pass. AT-176 adds descriptive paired mean difference, standard error and Cohen dz with failed/missing-pair counts; 4 synthetic numerical tests pass. AT-178 versions paired report input to require an explicit frozen-input or closed-loop mode; frozen-input mode rejects mission outcomes and report text limits causal interpretation. Focused tests pass (see [experiment report](experiment-report.md)). No concrete mission adapter is present. Preflight rejected Darwin 27.3.1 arm64 against the macOS 15 profile, found Ninja missing and no supplied PX4 checkout. No baseline or delayed mission was executed and no paired outcome was captured; P0-07 remains open pending an adapter wired to the delay queue and recorder on the supported pinned host. |
| P0-08 | `test_bundle.py`, `test_bundle_replay_process.py`, `test_synthetic_bundle_fixture.py`, `test_experiment_report.py`, `test_experiment_review_bundle.py`; [bundle integrity](bundle-integrity.md), [report](experiment-report.md). | AT-150 opens the synthetic bundle with a fresh Python process and reproduces forward, backward and repeated inclusive seeks. AT-180 adds an independently verified paired review bundle with input/report checksums and declared source links (2 focused synthetic tests pass); checksums do not authenticate sources or supplied claims. A real exported run bundle and recorded flight or simulator replay remain unverified. |
| P0-09 | `test_projection.py`, `test_clock_mapping.py`, `test_reorder.py`, `test_trajectory_metrics.py`, `test_bundle.py`; [schemas](schemas.md), [fidelity status](fidelity-status.md). AT-154 adds focused calibrated projection tests recorded above. | Component tests and documented limitations exist; end-to-end evidence, source coverage and run-specific uncertainties remain incomplete. Integrity checks do not authenticate provenance. |
| P0-10 | `tests/web/demo.test.mjs` (2 pass); `tests/test_asset_provenance.py` (5 pass); [public build](public-build.md), [recorded input bundle format](public-demo-bundle.md), [asset audit](release-provenance-audit.md). AT-181 adds a local recorded JSON position-sample loader requiring declared recording ID, HTTPS source, license and redistribution terms; malformed, unordered and nonfinite inputs are rejected. AT-182 makes `build-public.mjs` run the asset provenance gate before deleting or copying build files. AT-183 reruns `npm run build`: the gate still reports 27 findings (courtyard world hash mismatch, six visual-reference rights findings, and 20 scene provenance gaps) before creating `dist/public`. Focused provenance and demo tests pass. | A rights-cleared recording has not been supplied, so actual provenance, rights and recorded replay are unverified. The demo consumes positions only; its scene and camera remain synthetic. The build is intentionally blocked pending resolution of the asset findings. Playwright/Chromium are installed, but with no build artifact browser rendering, network inspection and offline behavior were not exercised. Publication remains outstanding. Bundle declarations are not authenticated. The current gate inventories visual assets under `scene/` and `docs/visual-references/`; it does not authenticate rights or cover every JSON/data/document/dependency file in the public build closure. See [AT-183 build evidence](public-build.md#at-183-public-build-verification-2027-01-01). |

## Release and visual gates

Section 12's visitor replay, reproducible SITL run, recorded data-source timing and frames, visible actual policy input, controlled replay and closed-loop comparison, and run-specific failure/drop/uncertainty reporting remain open. The repository documents source, setup, tests, licenses and provenance, but setup reproducibility and some asset rights remain open. Physical fidelity is not established; retain that qualification in all release material.

The [three reference boards](visual-references/README.md) are generated concepts, not screenshots or sensor evidence. No acceptance screenshots are checked in. [Replay browser test](replay-browser-test.md) describes a prior failed browser attempt and how to capture diagnostic fixture screenshots; it did not capture any. The [facade projection](../scene/fixtures/facade-projection.png) and texture fixtures are analytical or CPU-generated studies, not simulator captures. Section 37 still requires desktop live, paused, disconnected, replay and comparison screenshots; 100% zoom inspection; actual sensor and observer images at three mission points; hardware, scene hash, renderer settings and measured delivery rate; keyboard and non-color status checks; motion artifact review; missing-data review; and documented deviations from the boards. Screenshots alone cannot validate motion or physical fidelity.

## Reproduce the available checks

From the repository root, with Python 3 and Node/npm installed, run the fast partition:

```sh
PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
node --test tests/web/build-manifest.test.mjs tests/web/comparison.test.mjs tests/web/demo.test.mjs tests/web/investigation-bookmarks.test.mjs tests/web/investigation.test.mjs tests/web/optical-flow.test.mjs tests/web/public-privacy.test.mjs tests/web/reference-materials.test.mjs tests/web/ulog-inspector.test.mjs
```

For browser integration, install dependencies and the matching browser, then build and run the browser partition:

```sh
npm ci
npx playwright install chromium
npm run build
node --test tests/e2e/*.test.mjs
```

For the optional real-data oracle, install `pyulog`, provide `AEROTRACE_ULOG_ORACLE_PATH` pointing to an authorized copy, and run `python3 -m unittest -v tests.test_ulog_oracle`. For native integration, use the pinned host instructions in [compatibility](compatibility.md#executable-checks) and run `python3 scripts/preflight.py --live --px4-dir "$PX4_DIR"`. Missing oracle data, browser binaries, or native host prerequisites are dependency skips/failures, not evidence of acceptance.

Open `http://localhost:8000/web/` or `/web/demo.html` for the labeled synthetic workstation. Browser checks cover the fixture, not a recorded run. For an actual simulator attempt, use the separate [pinned setup and live preflight](compatibility.md#executable-checks); fixture output is not live evidence.

On 2027-01-01 at 13:00 UTC, the Python command ran 212 tests successfully, with 3 skipped; its printed live pass/fail messages were mocked test cases. `npm ci` and the sequential build and web tests passed (8 tests). npm reported an unapproved optional `fsevents` install script. These checks did not launch a simulator or a browser, validate a recording, or inspect screenshots. Previous attempts and limitations are recorded in the linked documents.

## Next work

1. Provision and capture the supported native camera and telemetry launch, including a reproducible dependency inventory.
2. Integrate recording and the visual baseline, preserve a mission (including failure), and connect recorded artifacts to synchronized replay.
3. Run matched clean and delayed closed-loop experiments, export both runs and verify independent local replay and reporting.
4. Capture and review the required visual states and mission viewpoints, resolve shipped asset rights, and verify a public recorded demo on a browser-capable host.

## Recorded ULog oracle increment (2027-01-01)

The opt-in direct-decoder comparison is documented in [ulog-oracle.md](ulog-oracle.md). With the external pinned sample path explicitly supplied and `pyulog==1.2.3` available, the real-data oracle ran without skipping and matched one instance, all 678 timestamps and samples, and selected position and velocity values against direct `pyulog.ULog` decoding. This is importer interoperability evidence only: those values are PX4 estimator outputs, not independent ground truth. The sample's data-specific redistribution rights remain unverified, and no physical flight or release gate is validated by this check.

## ULog dropout increment (2027-01-01)

The ULog import output now preserves pyulog dropout marks (`timestamp_us` parser anchor and `duration_ms`) and reports explicit dropout totals plus per-component unavailable-value counts. It does not synthesize start/end boundaries or fill values. Constructed tests cover dropout boundary values, malformed packet headers/payloads and preservation of the decoded sample count. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 19 tests with 5 skipped. The opt-in real-log oracle was skipped because `pyulog` is not installed and `AEROTRACE_ULOG_ORACLE_PATH` was not set; the external sample manifest size/hash check passed. Therefore the reference sample's actual dropout inventory remains unverified. No replay/UI integration or physical validation is claimed.

## ULog attitude increment (2027-01-01)

The importer now reads all `vehicle_attitude` instances and preserves quaternion reset values when present. PX4 `q` is explicitly Hamilton `(w,x,y,z)` from FRD body to NED earth; finite nonzero quaternions are normalized, while missing, nonfinite or zero-norm values are marked invalid with a reason. Constructed tests cover normalization, invalid/missing values, and optional reset fields. With temporary `pyulog==1.2.3` and the operator-supplied external sample, the focused importer/oracle command passed 16 tests. The real oracle verified one attitude instance, all 6,461 timestamps and samples, and first/middle/last normalized quaternion values against direct decoding; the attitude reset fields are absent in this sample, so reset behavior is synthetic-test-only. This demonstrates decoder interoperability, not ground truth, flight condition, physical or replay validation. Reference data rights remain unverified and the sample remains outside Git. Detailed fields and evidence are in [ulog-import.md](ulog-import.md) and [ulog-oracle.md](ulog-oracle.md).

## ULog flight-event increment (2027-01-01)

The importer now emits `flight_events` for observed changes in each decoded `vehicle_status` instance's `arming_state` and `nav_state`. It retains numeric enum codes, the record timestamp in PX4 boot-clock microseconds, and optional `nav_state_timestamp` separately. Human-readable enum labels are scoped to the versioned [PX4-Autopilot v1.14.0 `VehicleStatus.msg`](https://github.com/PX4/PX4-Autopilot/blob/v1.14.0/msg/VehicleStatus.msg); unknown numeric values remain present with a null label because ULog does not establish the firmware definition version. Constructed tests cover arming and navigation changes, event ordering, repeated states, unknown values and source timestamps. The focused command `PYTHONPATH="$PYULOG_IMPORT_PATH" AEROTRACE_ULOG_ORACLE_PATH="$AEROTRACE_REFERENCE_DIR/px4-pyulog-sample.ulg" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 25 tests (`PYULOG_IMPORT_PATH` names the temporary external pyulog install). The real oracle verified the manifest hash and byte count and direct-decoded one `vehicle_status` instance with 294 records; all arming and navigation codes were 0, so this sample has no actual transitions. Transition behavior on changing recorded states is supported by constructed tests only. The sample remains outside Git; its data-specific redistribution rights are unverified. This increment does not integrate events with replay or validate physical flight behavior.

## ULog command-channel increment (2027-01-01)

The importer now emits setpoints and actuator topics in a separate `command_channels` collection, distinct from estimator outputs. It preserves each topic and instance, every source record timestamp, optional sample timestamp, field name and decoded value. Explicit unit tags are limited to the fields documented in [PX4 VehicleAttitudeSetpoint](https://docs.px4.io/main/en/msg_docs/VehicleAttitudeSetpoint), [VehicleRatesSetpoint](https://docs.px4.io/main/en/msg_docs/VehicleRatesSetpoint), and [ActuatorOutputs](https://docs.px4.io/main/en/msg_docs/ActuatorOutputs); preserved fields without a supported interpretation are listed in `unsupported_fields`.

Focused validation ran with `pyulog==1.2.3` and the externally supplied manifest-pinned sample: `PYTHONPATH="$PYULOG_IMPORT_PATH" AEROTRACE_ULOG_ORACLE_PATH="$AEROTRACE_REFERENCE_DIR/px4-pyulog-sample.ulg" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 27 tests. The direct-decoder oracle verified the manifest size/hash and all 14,300 command records and fields across four instances/topics: 3,269 `actuator_controls_0`, 1,311 `actuator_outputs`, 3,272 `vehicle_attitude_setpoint`, and 6,448 `vehicle_rates_setpoint`. Unsupported fields in this sample are the `actuator_controls_0.control[]` entries, both legacy scalar `thrust` fields, and the attitude-setpoint gear/validity/reset/flags fields. Values remain preserved but are not interpreted. Actuator outputs use vehicle-configured natural units. The ULog's firmware schema/version is not established, so current official message definitions support only the documented tags, not a claim that the sample used that exact schema. This is decoder interoperability evidence, not ground truth or physical validation; sample rights remain unverified and bytes remain outside Git. Replay/UI integration is still open.

## ULog local privacy export increment (2027-01-01)

The CLI now recursively filters common geographic and identifying metadata keys by default before emitting imported JSON to stdout or a caller-selected local `--output` file. A constructed leakage test checks nested latitude/longitude/GPS, UUID/serial, name, metadata and source-path markers while checking retained local NED and timestamp fields. PX4's [ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format) is self-describing and can contain metadata; the importer still restricts decoded topics, and the filter is an additional output boundary. `vehicle_local_position` contains local NED values ([PX4 definition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition)); those values and boot-clock timing remain in exports and can support site or identity inference when matched with route, map, imagery, timing or outside records. Unknown key names and identifying text embedded in ordinary values can pass through. This is a local convenience filter, not an anonymity guarantee or external sharing approval. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 28 tests with 5 skips: four pyulog-dependent tests skipped because pyulog is unavailable, and the external-log oracle skipped because its opt-in path was not set. No real-log privacy scan or external sharing review was performed.

## Recording export redaction (AT-147, 2027-01-01)

The ULog CLI now wraps recursively filtered recording data in a versioned envelope that states removed data categories, retained local NED exposure, limitations, and the official PX4 ULog format reference. Recording source attribution and redistribution rights are explicitly marked not supplied; this does not establish that any recording is publishable. Focused constructed tests cover nested identity aliases (`operator`, `uid`, `name`), credentials, private path markers, global coordinates and retained local NED/timestamps. The key filter is defense-in-depth only: unknown aliases and identity embedded in ordinary values may remain, and retained motion/timing can support inference. No real recording was available for a privacy scan or attribution review. Evidence: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import`.

## Browser ULog inspection increment (2027-01-01)

The static browser workstation now accepts a local privacy-filtered JSON export from `scripts/import_ulog.py` and displays topic/instance sample counts, export provenance fields, observed local-position and attitude reset-counter changes, importer warnings, unavailable component counts, and recorded dropout totals. A generated sanitized fixture covers the browser path; it is not a flight recording. The focused check `node --test tests/web/ulog-inspector.test.mjs tests/web/public-build.test.mjs` validates summary behavior and that the panel and fixture ship in the static build. The synthetic fixture tests the UI behavior, while the oracle and temporary export check decoder interoperability and data-shape compatibility with one external recording. The opt-in real-log oracle ran with `pyulog==1.2.3` and the operator-supplied external sample. The same sample was imported to a temporary privacy-filtered JSON export and passed through the browser summary function, which reported 6 estimator/command instances, 0 observed reset-counter changes, 0 importer warnings, and 4 recorded dropouts. The panel reads JSON, not raw ULog bytes, does not synchronize the PX4 boot clock to simulation/UTC, and cannot count `vehicle_status` records because the current importer exports status transitions only. See [ULog import](ulog-import.md) for PX4 primary-source field references and importer limits. The external sample stays outside Git because redistribution rights are unverified.

## ULog clock inventory increment (2027-01-01)

At 2027-01-01 14:34 UTC, the importer added a per-stream clock inventory for all timestamps it exports. Each stream reports units (`us`), record count, observed numeric range, monotonicity, duplicate indices and backward-step indices while retaining input order. Streams are grouped by declared clock label; PX4 ULog values remain `px4_boot_us_unaligned`. A mixed-domain test verifies PX4 boot and simulation domains stay separate and that the conversion guard refuses a cross-domain conversion unless an explicit mapping is supplied. Focused command `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 30 tests with 5 skips (four optional-pyulog tests and the opt-in external-log oracle). No simulator-time records or mapping are available in this import path, and no range establishes synchronization, drift, origin, or physical flight timing. Clock-inventory behavior is constructed-data evidence only; the external log was not re-imported in this work block.

## Affine clock mapping estimate (2027-01-01)

`aerotrace.clock_mapping.estimate_mapping` fits offset and drift from caller-supplied explicit `ClockAnchor` pairs. It uses a median pairwise line for candidate rejection, a caller-provided residual cutoff, and an ordinary least-squares refit. It returns the slope, fitted origin, signed per-input residuals, rejected input indices, and a conditional uncertainty bound. It cannot create pairs from independent streams or arrivals. See [clock mapping](clock-mapping.md) for the formula, assumptions, and NIST references.

At 2027-01-01 14:38 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_clock_mapping` passed 7 tests, and `git diff --check` passed. Synthetic tests cover a known offset and 0.2% drift, a single outlier, insufficient and degenerate evidence, and explicit-pair-only input. No real paired timestamps were supplied. The threshold and anchor uncertainty bounds are caller judgments; source measurement error is not modeled separately, and a low residual does not prove pair provenance or synchronization. This estimate is not yet connected to ULog import or replay, so P0-05/P0-06 synchronization acceptance remains open.

## Clock discontinuity segmentation (2027-01-01)

`split_mapping_segments` partitions caller-supplied paired anchors in input order at duplicate or backward source/target timestamps. It retains broken adjacencies as explicit unmapped intervals and marks isolated anchors that cannot support interpolation. The official [PX4 ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format#special-fields) requires timestamps to increase monotonically within one message series; the implementation reports violations and does not reorder or repair samples. At 2027-01-01 14:42 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_clock_mapping` passed 10 tests and `git diff --check` passed. Synthetic cases cover reboot-shaped source reset, duplicate stamps, out-of-order source data, and duplicate/backward target timestamps. The helper does not confirm reboot cause, choose a segment from timestamp alone, detect unobserved resets, or integrate with import/replay. No recorded or physically measured paired timestamps were available.

## Investigation clock alignment display (2027-01-01)

The exact-cursor Investigation panel now displays the source clock and source timestamp, mapped simulation timestamp, conditional uncertainty, and sample age/stale state. Unsupported mappings expose unavailable mapped time and uncertainty with an explicit reason. The original hand-authored aligned fixture is retained; additional synthetic fixtures cover absent mapping anchors, a reset requiring a new segment, and a mapped sample older than its 250 ms fixture limit. The uncertainty and timestamps are shown in nanoseconds. The stale limit is only a fixture setting, not a validated operational threshold. Clock pairing must come from explicit observations; the cited [NIST one-way time-transfer discussion](https://tf.nist.gov/time/oneway.htm) describes path-delay bias, and the [PX4 ULog timestamp rule](https://docs.px4.io/main/en/dev_log/ulog_file_format#special-fields) informs refusal across non-increasing samples.

At 2027-01-01 14:58 UTC, after the first build reported the absent `node_modules/three/build/three.core.js` dependency, `npm ci --ignore-scripts --cache /tmp/aerotrace-at117-npm` installed the lockfile dependencies. `npm run build && node --test tests/web/investigation.test.mjs tests/web/public-build.test.mjs && git diff --check` then passed: static build succeeded and both browser-side tests passed. The focused test checks mapped source/mapped/uncertainty display, missing mapping, reset reason, stale age, and exact-cursor fallback. This is synthetic UI behavior only: no browser automation, real paired observations, recorded stream integration, reset detection from a real stream, or physical validation was performed. The existing investigation acceptance gate remains open.

## Frame convention transforms (2027-01-01)

`aerotrace.frame_transform` provides a rigid point transform in metres with explicit source/target frame names, origin IDs and right-handed declarations. It rejects left-handed declarations and improper rotation matrices. `ned_to_enu` maps `(north, east, down)` to `(east, north, up)` with a common explicit origin. Composition validates both the intermediate frame and origin and keeps a separately supplied ENU-to-scene rotation and offset explicit. Axis definitions and PX4's EKF-local origin are based on the official [PX4 VehicleLocalPosition definition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition) and [PX4 frame-convention guide](https://docs.px4.io/main/en/tutorials/motion-capture#coordinate-frames).

At 2027-01-01 14:47 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_frame_transform` passed 3 constructed tests: independent NED basis vectors, a +90° scene rotation with a nonzero origin offset, and rejection of incompatible origins and reflections. No live or recorded origin alignment was available. The helper handles points only, is not integrated into telemetry or replay, and does not convert velocities, uncertainties or orientations. Caller-established units and origin correspondence remain required; P0-05/P0-06 transform acceptance remains open. See [frame transform details](frame-transform.md).

## Pose interpolation (2027-01-01)

`aerotrace.pose_interpolation.interpolate_pose` linearly interpolates position and performs shortest-path quaternion spherical interpolation between strictly ordered, same-frame, same-segment samples. A configured `max_sample_age_ns` bounds both bracket distances. Requests outside the sample range, across a segment/reset boundary, across frames, or beyond freshness are rejected. Exact timestamp matches return the original sample. Quaternion sign handling follows the official [ROS 2 tf2 quaternion implementation](https://github.com/ros2/geometry2/blob/rolling/tf2/include/tf2/LinearMath/Quaternion.hpp). See [pose interpolation](pose-interpolation.md) for API assumptions and limits.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_pose_interpolation` passed 5 constructed tests. Cases cover midpoint position/orientation, antipodal quaternion representation, exact matches, freshness limits, extrapolation rejection, reset boundaries, frame mismatch, timestamp ordering and invalid quaternion norm. The helper is not connected to telemetry, recording or replay, does not map clock domains or convert coordinate frames, and cannot discover resets; callers must supply segment IDs from trusted run/boot context. No recorded or physically measured pose was available. Interpolating poses does not fill missing camera frames and does not close P0-05/P0-06.

## Stream alignment audit (2027-01-01)

`aerotrace.stream_alignment_audit` now summarizes coverage, nearest-sample skew and declared-period gaps for timestamp streams already in a common clock. See [stream alignment audit](stream-alignment-audit.md) for the method, PX4 source references and recorded-log output. The paired camera/action/pose fixture is constructed-data evidence. On the pinned external ULog, the setpoint action proxy and local-position pose proxy were audited in the PX4 boot-clock domain; 3,272 and 678 samples were present, respectively. No camera records were present, so this does not meet the aligned camera/action/pose gate. The diagnostic period is the median observed interval, the 5 ms skew limit is an explicit analysis setting, and gap/skew results do not establish loss or synchronization uncertainty. Focused validation: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_stream_alignment_audit` passed 3 tests; the same report was generated by `PYTHONDONTWRITEBYTECODE=1 python3 scripts/audit_stream_alignment.py "$AEROTRACE_ULOG_ORACLE_PATH"`. No replay integration or physical validation is claimed.

## Versioned alignment report increment (2027-01-01)

`aerotrace.alignment_report` exports schema `aerotrace.alignment-report` v1
with affine clock fit parameters, explicit paired anchors, signed residuals,
rejected indices, conditional uncertainty, inclusive validity windows and
no-extrapolation policy. The paired frame transform includes frame/origin IDs,
rotation, translation in metres, handedness and caller-supplied provenance.
Import validates the versioned schema and lets consumers require expected clock,
frame and origin identities. Unknown versions, malformed coverage and
incompatible identities are rejected. Residual direction and the report's
limits are documented in [alignment report](alignment-report.md), with primary
references to NIST and PX4.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_alignment_report`
passed 7 constructed tests: JSON round-trip, retained residuals/provenance/
validity, incompatible identities, tampered validity and unsupported versions,
plus contradictory fit/residual/uncertainty, invalid provenance, and an
outlier-aware refit.
No real paired timestamps or measured transform were supplied, and no recorder
or replay consumer is integrated. The check demonstrates serialization and
validation behavior only; it does not establish synchronization or physical
frame alignment.

## Imported ULog trajectory profile (2027-01-01)

`aerotrace.trajectory_metrics.trajectory_profile` and
`scripts/evaluate_ulog_trajectory.py` now calculate descriptive component
coverage and reset-safe path statistics for supported imported PX4 local
position estimates. The method requires caller-declared frame and clock,
retains unavailable components, and refuses to bridge missing samples or
observed reset-counter changes. On the externally supplied manifest-pinned
sample, instance 0 had 678 records over 68.82988 s in its unaligned PX4 boot
clock, a median 100.081 ms sample interval, 678 available down positions, and
no north/east positions. Down range was 0.0139271170 m, first-to-last
displacement -0.0036500320 m, and adjacent-record total variation 0.1364286616
m. The full 3-D path length is therefore unavailable. No estimator error or
accuracy is calculated because this log has no independent truth stream.

The oracle ran with `pyulog==1.2.3` and `AEROTRACE_ULOG_ORACLE_PATH` set to the
operator-supplied pinned sample. Its record-by-record reset-field comparison
matched direct decoding; the four present position reset counters each had
zero changes. All four dropout marks and their durations matched direct
decoding exactly. The command `PYTHONPATH="$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_trajectory_metrics tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data` passed 35 tests, including the non-skipped real-log oracle. Details, exact commands and limits are in
[trajectory metrics](trajectory-metrics.md). This does not satisfy recorded
truth comparison, simulator-time alignment, replay, physical validation or
the P0 closed-loop experiment gate.

## Reference comparison and report import hardening (2027-01-01)

`aerotrace.reference_comparison` and `scripts/compare_log_segments.py` now
produce a deterministic descriptive report from two caller-selected segments.
The output labels nanosecond time and metre positions, per-axis valid/missing
counts, observed trajectory summaries, reset boundaries, and limitations. It
requires the selections to declare the same frame and clock, but it does not
verify that clock identities are truly shared, pair samples, control run
conditions, or infer causal effects. See [reference comparison](reference-comparison.md).
Synthetic tests verify deterministic JSON-safe output, component coverage,
missing values, and incompatible frame/clock rejection. No pair of recorded
flight segments was supplied.

The alignment importer now recomputes the least-squares fit from its declared
inlier anchors and rejects contradictory slope, origin, residual, uncertainty,
nested provenance, and nonfinite provenance values. It also reconstructs robust
candidate residuals and rejects outlier partitions that no integer threshold
could produce. Schema v1 omits the original cutoff, so the exact threshold is
not recoverable. The trajectory profile no longer reports first-to-last displacement
across observed reset-counter changes, including transitions hidden by an
unavailable position record. At 2027-01-01 15:15 UTC,
`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_alignment_report tests.test_trajectory_metrics tests.test_reference_comparison`
passed 15 tests; `git diff --check` passed. This is constructed-data evidence
only, with no recorded segment comparison or physical validation.

## Native environment discovery (AT-121, 2027-01-01)

`scripts/preflight.py` now reports exact host, interpreter, `gz-sim`, and
native build command versions, plus the PX4 full HEAD, tag, recursive
submodule status, and dry-run camera SITL target. It prints corrective
commands for missing tools, an incomplete checkout, and mismatched profile
components. The 15:18 UTC host probe found Python 3.10.18 and Gazebo
`gz-sim 8.16.0`, but macOS 27.3.1 is outside the documented Sequoia arm64
binary target, Ninja is missing, and `$HOME/PX4-Autopilot` is untagged at
`bfb48ad17e1afbad2220207f51cf5fb7e3fc7cd0` with 28 unresolved recursive
submodules. No simulator was running (`gz topic -l` reported `No route to
host`), so no live camera or telemetry evidence exists. The native findings,
commands and setup references are in [compatibility.md](compatibility.md).
The pinned recipe now installs `px4-sim` before the tagged helper, addressing
its fresh-host skip branch, and provides a 51-distribution hash-locked Python
resolution. Lock validation is not a native Homebrew lock. The recipe was not
run on its supported macOS 15 target; no clean launch or live topic capture is
claimed. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_preflight
tests.test_setup_recipe` validates preflight behavior and recipe/lock shape,
not PX4/Gazebo runtime behavior.

## Supported PX4/Gazebo setup recipe (AT-122, 2027-01-01)

`docs/compatibility.md` now gives a clean macOS 15 Sequoia arm64 setup path
for CPython 3.10.18, PX4 v1.16.0 at full commit
`6ea3539157ca358c70a515878b77077af7d4611d`, and Gazebo Harmonic. The
versioned PX4 helper only attempts to install `px4-sim` when Homebrew already
reports that formula or `--reinstall` is used. The recipe installs the formula
explicitly before invoking `--sim-tools`, covering the clean-host branch.

`locks/px4-v1.16.0-macos-arm64-py310.lock` pins 51 Python distributions with
SHA-256 artifacts. It was resolved from PX4 v1.16.0's official
`Tools/setup/requirements.txt` (source SHA-256
`4d7629de0147b76b8b74cdb2b60039f6dcab61f11ecf7bb938839e85b86027f3`) in a
fresh CPython 3.10.18 venv with pip 23.0.1. The lock passed
`env -u PYTHONPATH /tmp/aerotrace-px4-lock-venv/bin/python -m pip install --dry-run --require-hashes --ignore-installed -r locks/px4-v1.16.0-macos-arm64-py310.lock`.
The temp venv and resolver report are not repository artifacts. Homebrew native
formula and transitive dependency versions remain unlocked.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_preflight tests.test_setup_recipe`
passed 12 tests. `git diff --check` passed. The current host probe still finds
macOS 27.3.1, an untagged PX4 checkout with 28 unresolved recursive submodules,
and no supported clean-host launch evidence. No PX4/Gazebo process or live
sensor message was validated. P0-01 therefore remains open, and the actual
macOS 15 setup and camera/odometry smoke commands remain untested.

## Local SITL process supervisor (AT-123, 2027-01-01)

`scripts/sitl_supervisor.py` wraps the documented pinned camera launch
`make px4_sitl gz_x500_mono_cam`. It checks caller-selected loopback UDP ports
before launch, captures combined output in an append-only log, rejects an
early child exit inside a bounded startup window, and terminates the process
group on Ctrl-C with a five-second escalation to force kill. PX4 v1.16's
official [simulation guide](https://docs.px4.io/v1.16/en/simulation/) is cited
for the make-target contract and explains why the supervisor does not assume
local port assignments. Port probing is an availability check with a race
before process bind; remaining alive through the window does not establish
simulator or sensor readiness.

At 2027-01-01 15:31 UTC,
`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_sitl_supervisor
tests.test_preflight tests.test_setup_recipe` passed 17 tests. They used fake
processes and a temporary occupied UDP port. `python3 scripts/preflight.py`
reported Python 3.10.18, Gazebo `gz-sim 8.16.0`, macOS 27.3.1 arm64 (outside
the supported macOS 15 profile), missing Ninja, and no PX4 checkout supplied.
The native supervisor launch was not attempted because this environment does
not have a verified pinned PX4 checkout; no live Gazebo, camera or telemetry
validation is claimed. P0-01 remains open.

## Gazebo topic discovery (AT-124, 2027-01-01)

`scripts/discover_gazebo_topics.py` discovers locally advertised Gazebo
Transport names and inspects their publisher message types. Its optional
`--probe` mode requires explicit distinct camera and pose topics, then validates
one image and one odometry pose sample. Parser and probe validation evidence,
the official Gazebo Transport source, exact command and limitations are in
[Gazebo topic discovery](gazebo-topic-discovery.md).

At 15:36 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_gazebo_topics tests.test_gazebo_camera tests.test_preflight` passed
19 tests using mocked CLI responses and constructed payloads. The actual
`python3 scripts/discover_gazebo_topics.py --timeout 5` attempt returned an
empty topic listing. No actual topic name/type or message sample was discovered,
and no live probe was run. The pinned SITL is not active/available in this
environment, so P0-01 live sensor acceptance evidence remains open.

## Continuous Gazebo camera transport (AT-125, 2027-01-01)

`aerotrace.gazebo_camera.CameraStream` starts a continuous `gz topic -e`
receiver with a bounded FIFO, drop-newest backpressure, per-process drop and
malformed-message counters, and disconnected/stopped status. Frames retain the
Gazebo header timestamp and UTC arrival time. The adapter preserves an optional
`frame_id` only when a publisher places exactly one nonempty value in generic
header metadata; Gazebo Image has no dedicated frame-ID field. Details and
versioned Gazebo message/CLI sources are in [camera transport](gazebo-camera.md).

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_gazebo_camera`
passed 6 tests. These are constructed payloads and mocked processes, including
queue overflow and stream disconnect. The local `gz topic -h` reports
continuous echo and JSON output support, but topic discovery previously
returned no topics, so no live camera frame or transport rate was observed.
Source clock meaning, real frame-ID metadata, policy delivery and physical
camera behavior remain unverified; P0-01 and P0-03 remain open.

## Loopback MAVLink telemetry receiver (AT-126, 2027-01-01)

`MavlinkTelemetryReceiver` binds only IPv4 loopback, requires an explicit
MAVLink v2 dialect, accepts bounded UDP datagrams and maps packet-header
identity plus `LOCAL_POSITION_NED` into the existing unaligned-clock telemetry
contract. It records inferred sequence gaps, duplicates, out-of-order packets,
malformed datagrams, and source-filter misses separately. The opt-in
`scripts/probe_mavlink_telemetry.py` listens for an already configured SITL
stream; it does not configure message rates. MAVLink `LOCAL_POSITION_NED` units
and NED axes are documented by the [official common message definition](https://mavlink.io/en/messages/common.html#LOCAL_POSITION_NED).

The PX4 setpoint metadata follow-up is pinned to the [PX4 v1.16
`VehicleRatesSetpoint`](https://docs.px4.io/v1.16/en/msg_docs/VehicleRatesSetpoint):
rate fields are body FRD, while `thrust_body` is a normalized `[-1,1]` vector
in body NED axes and multicopter upward demand is usually negative Z. The
importer unit tag now captures these frame/sign details; targeted tests check
the affected fields and ensure the legacy scalar `thrust` remains unsupported.

At 2027-01-01 15:50 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_telemetry tests.test_ulog_import` passed all 31 tests. Generated
MAVLink v2 packets exercised valid parsing, header
identity, malformed input, source filtering, sequence wrap/gaps, duplicate and
out-of-order handling. The opt-in SITL probe was not run because no configured
PX4 endpoint/topic stream was available. No live endpoint, SITL identity,
message rate, clock alignment, Gazebo-origin transform, physical behavior or
loss rate is established. Sequence gaps are inferred from visible per-source
packet sequence values and may include packets unrelated to the selected
telemetry mapping.


## SITL clock bridge increment (2027-01-01)

At 2027-01-01 15:54 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_sitl_clock_bridge tests.test_clock_mapping` passed 13 tests. The new bridge seam accepts explicit source/simulation pairs and uncertainty, retains reset segmentation, and feeds only a strictly increasing run to the existing estimator. Runtime evidence is unavailable: no PX4 Makefile was present at the expected operations checkout path and `gz topic -l` returned no topics. These constructed tests do not establish a native mapping or satisfy P0-05/P0-06. See [clock mapping](clock-mapping.md) for source-interface references and the exact dependency gap.

## Recorder event sink increment (AT-141, 2027-01-01)

`aerotrace.live_recorder.LiveRecorder` accepts camera frames from
`CameraStream.receive()`, mapped samples from `MavlinkTelemetryReceiver.recv()`,
and policy request/response events through explicit recorder methods. It stores
camera bytes by SHA-256 and appends timestamp/provenance-bearing JSONL event
records. A bounded FIFO queue rejects new records on overflow and exposes the
drop count; callers must retain/report that counter. File data is synced before
the event sink acknowledges work. Python documents bounded `Queue(maxsize)`
semantics and `os.fsync` behavior in its [queue](https://docs.python.org/3/library/queue.html)
and [os](https://docs.python.org/3/library/os.html#os.fsync) references.

At 2027-01-01 16:00 UTC, `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3
-m unittest -v test_recording_lifecycle` passed 5 tests, including a child
process interruption after syncing an event, preserved camera bytes and hash,
telemetry/policy event order, normal close, and explicit recovery status.
Inputs were constructed fixtures; no Gazebo or PX4 endpoint was connected, and
the policy adapter is not yet invoked by a mission runner. The sink does not
map source clocks, synchronize camera with telemetry, or prove frame delivery
to a policy. Queue overflow can discard new events and is surfaced as a count.
This is recorder API and crash-recovery evidence, not live SITL acceptance for
P0-05.

## Replay playback controls (AT-162, 2027-01-01)

Playback state and API values now name milliseconds explicitly (`cursorMs`,
`durationMs`, `stepMs`, and `seek(valueMs)`); rate remains a dimensionless
multiplier. Focused checks: `node tests/browser/playback.mjs` and
`node tests/browser/timeline.mjs` passed. Deterministic clock cases cover
pause accounting, each supported speed, clamped
start/end seeks, end stopping, step-pauses, seeking during playback and
advancing from the new seek origin. These are synthetic-clock and constructed
DOM checks; native rendered browser behavior and synchronized recorded-run
playback remain unverified. Browser monotonic-time units follow the
[High Resolution Time specification](https://www.w3.org/TR/hr-time-3/#sec-monotonic-clock).

## Replay import recovery (AT-168, 2027-01-01)

The local recorded ULog summary importer now reports malformed JSON separately
from an incompatible export schema, keeps the previously rendered summary on
failure, and clears the file input so a replacement (including the same
filename) can be selected and retried without reloading the workstation. The
focused check `PYTHONDONTWRITEBYTECODE=1 node --test
tests/web/ulog-inspector.test.mjs` passed 3 tests, including successive parse
and schema failures through the same mounted import control. This workstation
does not yet load evidence bundles or bundle-referenced image assets; recovery
for corrupt bundles and unavailable replay images remains open. No native
browser or recorded replay bundle was available for validation.

## Replay performance (AT-170, partial; 2027-01-01)

Added an opt-in `max_samples` bound to `ReplayIndex`. It keeps the newest
samples by simulation time and copies only the retained tail, preserving the
unbounded behavior for existing callers. A deterministic synthetic benchmark
at `scripts/benchmark_replay_index.py` measures build time, traced peak memory,
and seek median/p95; method and limitations are recorded in
[replay index](replay-index.md). On the 9,000-sample, 16 KiB mutable-payload
fixture, the uncapped index used 143.9 MiB traced peak and the 1,200-sample
cap used 19.3 MiB. Three thousand in-range seeks measured 0.0096 ms p95 uncapped and
0.0067 ms capped, so measurements justify a memory cap, not a seek algorithm
change.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_replay_index`
passed 4 tests, including latest-sample retention, zero cap, cap validation
and source-payload isolation. This is synthetic in-memory evidence, not a
measurement of recorded bundle loading, browser playback, or target hardware.
Callers using a cap cannot seek before the retained time range. No real long
recording was available; the PRD P0-06 recorded-run performance and replay
acceptance remain unverified.
## Fresh-checkout install diagnostics (AT-187, 2027-01-01)

At 20:03 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 scripts/diagnose_install.py`
reported Python 3.10.18, Node 24.19.0 and npm 11.17.0 matching the repository
profile. It found pyulog, OpenCV and Pillow, plus git, make, cmake, clang and
Gazebo 8.16.0; Ninja was absent and reported optional. The diagnostic only
queries versions and module availability. `PYTHONDONTWRITEBYTECODE=1 python3
-m unittest -v tests.test_diagnose_install` passed 2 tests, including mocked
missing Node/npm, decoders and native tools; `git diff --check` passed. This
checks report behavior without uninstalling or changing host dependencies. It
does not establish a clean OS install, build-tool completeness, PX4 setup,
browser rendering, or simulator launch. P0-01 remains open pending the supported
macOS 15 setup and successful captured SITL launch described above.

## Developer architecture guide (AT-190, 2027-01-01)

Added [developer architecture guide](developer-architecture.md) describing the
implemented native observation path from Gazebo camera and PX4 MAVLink
receivers through `NativeCaptureSession` and `LiveRecorder` to the loopback
`/api/native` browser poll. It distinguishes that path from the standalone
policy conversion/process components and the fixture-backed replay UI. The
guide records the missing native clock/calibration, policy delivery, setpoint,
and recorded-run browser connections; it does not claim end-to-end live policy
execution. Examples were checked against the CLI, endpoint handler and browser
poll implementation. No new external technical claim was needed; standard
library references point to Python's official queue and HTTP server docs.

At 2027-01-01 20:46 UTC, `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests
python3 -m unittest -v tests.test_native_capture
tests.test_recording_lifecycle tests.test_policy_camera
tests.test_policy_process` passed 22 tests. `node --check
web/native-workstation.mjs`, `node tests/browser/native-workstation.mjs` and
`git diff --check` passed. These are component and constructed-fixture checks;
they do not establish a running PX4/Gazebo stream, exact policy-input delivery,
or browser replay of a captured recording. P0-03 through P0-06 remain open as
described in the guide.

## Native failure recovery (AT-191, 2027-01-01)

Native capture status now includes recovery steps when the configured Gazebo
image topic is unavailable or no camera/telemetry sample has arrived. The
recording CLI places startup inside its cleanup guard, so a workstation startup
failure also closes the camera receiver, telemetry socket and recorder. Focused
integration checks exercised an unavailable publisher, child-process death
with an incomplete recording, interrupted-run recovery and capture shutdown.
Recovered status includes a review-and-restart action so partial data is not
mistaken for a complete run.
At 2027-01-01 21:00 UTC, `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3
-m unittest -v tests.test_native_capture tests.test_recording_lifecycle
tests.test_gazebo_camera` passed 23 tests. `python3 -m py_compile
aerotrace/native_capture.py scripts/record_native_streams.py
tests/test_native_capture.py` and `git diff --check` passed. These checks use
constructed fixtures and mocked Gazebo discovery; no PX4/Gazebo native runtime
failure was induced on a SITL host. Simulator
recovery and live topic behavior remain unverified; P0-01 and P0-03 remain open.

## Native camera readiness repair (2027-01-01)

`CameraStream.start()` now retries Gazebo publisher discovery until its bounded
monotonic deadline, accepts only an exclusively advertised `gz.msgs.Image`
publisher, and reports the last discovery/type error on timeout. Native
observation gives camera and clock discovery the same readiness timeout and
checks owned SITL liveness during camera discovery. Native mission CLI discovery
uses the owned `GZ_PARTITION` and the same liveness check. Startup failure leaves
the stream disconnected and close remains safe; successful discovery followed
by an immediately ended subscriber is reported as a stream exit.

At 2027-01-01 21:36 UTC, `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3
-m unittest -q tests.test_gazebo_camera tests.test_native_observation
tests.test_native_mission tests.test_native_capture tests.test_run_native_cli`
passed 30 tests, including delayed publisher advertisement, wrong publisher
type, bounded timeout, owner exit, cleanup, and the sanitized native `gz.msgs.Image`
schema. That schema retains observed metadata and substitutes illustrative
pixels; it is not a raw camera capture. Full discovery ran 430 tests with 6
skipped but has 3 unrelated failures: a flaky zero-timeout MAVLink socket test,
and two public asset provenance checks because the declared `node_modules/three`
build inputs are absent. No real native startup was attempted. The existing
host limitation remains separate: the `x500_mono_cam` build diagnostic required
a temporary configuration omitting the unused optical-flow plugin, which was
restored afterward; this repair does not resolve that dependency/build issue.

## Native mission GCS and prearm readiness repair (2027-01-01)

The native mission now sends a MAVLink v2 GCS `HEARTBEAT` from system 255,
component 190 at 1 Hz from mission startup through cleanup. Before sending the
arm command, it requires a newly received finite `LOCAL_POSITION_NED` sample
and PX4 `ESTIMATOR_STATUS` flags for attitude, horizontal/vertical velocity,
relative horizontal position and vertical AGL position. The wait is bounded
and records the observed flags. PX4 `STATUSTEXT` is retained for readiness
timeouts; command rejection includes `COMMAND_ACK.result` and
`result_param2`. No force-arm or safety-check override is used. MAVLink defines
the GCS heartbeat type/autopilot identity and estimator validity flags in the
[Common Message Set](https://mavlink.io/en/messages/common.html); the heartbeat
service describes periodic presence signaling
([MAVLink heartbeat protocol](https://mavlink.io/en/services/heartbeat.html)).
PX4 documents preflight and arming-check status separately
([PX4 flight readiness](https://docs.px4.io/main/en/flying/pre_flight_checks)).

## GCS heartbeat startup and liveness repair (2027-01-01)

The mission waits for a valid PX4 system 1/component 1 heartbeat on the control
socket before starting the GCS sender. Startup performs a bounded retry of the
first UDP send; the periodic thread starts only after that send succeeds. Later
send failures are retained and surfaced by a fail-closed freshness check before
arm. PX4's matching `COMMAND_ACK` and existing estimator/prearm checks remain
authoritative. PX4 v1.16.0 source shows `MAV_TYPE_GCS` updates
`_heartbeat_type_gcs` in the receiver, Commander clears `gcs_connection_lost`
from telemetry status, and the arming check reports the GCS-link failure. Its
vehicle heartbeat has no direct GCS-connected field, so the local gate records
a recent successful UDP send, not confirmed PX4 receipt. Sources: [v1.16.0
receiver](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/mavlink/mavlink_receiver.cpp),
[Commander](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/commander/Commander.cpp),
and [arming check](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/commander/HealthAndArmingChecks/checks/rcAndDataLinkCheck.cpp).

Focused verification: `python3 -m unittest tests.test_sitl_control
tests.test_run_native_cli -q` passed 38 tests, including initial connection
refusal then success, persistent startup refusal, periodic thread failure,
cleanup, startup ordering, and the arm gate. Pinned local SITL preflight failed:
host is Darwin 27.3.1 rather than macOS 15, Ninja is missing, and
`/Users/pcg/PX4-Autopilot` is not pinned v1.16.0 (it is v1.18.0-alpha1-derived)
with 28 recursive submodule mismatches. No SITL retry, live ACK, or recorded
native outcome was possible. Full discovery ran 470 tests, skipped 6, and
reported 2 unrelated asset-provenance failures because four declared
`node_modules/three` build inputs are absent. Hosted GitHub status remains
unverified for this work block.

At 2027-01-01 23:29 UTC, `python -m unittest tests.test_sitl_control
tests.test_run_native_cli -q` passed 31 tests, including GCS heartbeat
encoding/source identity, readiness flags and timeout, invalid position, arm
denial reporting, mission arm ordering and launcher cleanup. Full discovery
with `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python -m unittest discover
-s tests -q` ran 463 tests with 6 skipped; two unrelated public asset
provenance tests failed because the declared `node_modules/three` license and
OrbitControls build inputs are missing. `git diff --check` passed.

Native SITL was not launched: `scripts/preflight.py --px4-dir` reports
macOS 27.3.1 outside the pinned macOS 15 profile, missing Ninja, and a local
PX4 checkout without the required v1.16.0 tag and recursive submodules. No
native arm, Offboard, setpoint or flight result is claimed. The latest visible
GitHub Actions run for `main` is green, but this detached, uncommitted change
has no GitHub run and therefore is not CI-validated.

## Numerical reference suite (AT-192, 2027-01-01)

Added five independent analytical tests for rigid transform rotation/translation,
pinhole projection, fractional position plus quaternion interpolation, exact-time
trajectory error, and reset-safe path metrics. References use direct hand
calculation (including large finite coordinates, a near-zero positive camera
depth, and a large finite trajectory error); no production math routine is used
to produce expected values. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_numerical_references` passed 5 tests. The projection equations and
intrinsic-coordinate convention are documented by the [OpenCV camera model](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html);
shortest-path constant-angular-rate rotation interpolation is described by
[SciPy Slerp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.transform.Slerp.html).
The transform fixture uses an explicit right-handed rigid rotation as defined by
the module's frame contract. Inputs named `position_m` and `timestamp_ns` do not
carry runtime unit tags: tests exercise explicit references and freshness limits,
but cannot automatically detect a caller who supplies millimetres or
milliseconds as bare numeric values. Extreme cases cover representative finite
values and overflow rejection, not exhaustive numeric conditioning or
uncertainty. These are synthetic component checks, not calibration, live sensor,
SITL, or physical validation; P0-09 remains open.

## Pinned ULog real-data validation (AT-193, 2027-01-01)

The real-data report at [ulog-real-data-validation-at193.md](ulog-real-data-validation-at193.md)
records manifest identity, commands and results for the privacy-filtered import
CLI and trajectory analysis path. Against the external pinned sample
(`pyulog==1.2.3`, 4,053,364 bytes,
`81952e6059bc095717e7911c010e07f85749d6b04d332a5ffc51575a3fd0a558`), import
reported 678 local-position samples, 6,461 attitude samples, 14,300 command
samples, four recorded dropouts and no warnings. Analysis found only down-axis
position valid; 3D path length is therefore unavailable. The focused import,
oracle, reference-data and real-analysis regression command passed 34 tests.
Unsupported command fields remain preserved without interpretation. Rights are
unverified, so the log remains outside Git. This is decoder interoperability and
descriptive estimator evidence, not independent ground truth, synchronized
replay, physical validation or a passed release gate.

## Held-out real reference assessment (AT-194, 2027-01-01)

Assessed the official UZH-FPV dataset as a permitted real-flight reference
candidate. Its authors describe laser-tracker pose references and CC BY-NC-SA
3.0 terms, but the source has no AeroTrace policy mission outcome labels and
some benchmark ground truth is withheld. The official host timed out; no
sequence was obtained, hashed or evaluated. Therefore trajectory residuals and
mission outcome/coverage metrics remain unavailable. The existing mission
evaluator's 3 passing focused tests still cover only synthetic contract data.
See [held-out mission evaluation](policy-mission-evaluation.md#independent-real-reference-source-assessment-at-194).

## Failed mission inspection usability evaluation (AT-197, 2027-01-01)

Added an explicit evidence-boundary note beside synthetic failure bookmarks and a Playwright task path for selecting the 4.000 s synthetic tracking-loss bookmark, checking its time and confirming the missing telemetry sample. `node tests/browser/timeline.mjs` passed. The public asset build passed with 0 provenance issues. The Playwright browser walkthrough was attempted after installing Chromium into temporary storage, but Chromium could not launch in this restricted macOS process environment (`bootstrap_check_in ... Permission denied (1100)`). No real failed-mission recording was available; this finding applies only to the synthetic fixture. See [AT-197 usability evaluation](usability-evaluation-at-197.md).
## Configurable large replay limit (REPAIR-LARGE-REPLAY-LIMIT, 2027-01-02)

Added validated `max_bytes` plumbing through `open_bundle_replay`, `BundleReplaySession`, `seek` and `scripts/replay_bundle.py --max-bytes N`, preserving the 64 MiB default. Replay bundle imports load and validate the manifest before other inventory artifacts, so an oversized later file is reported without losing verified camera evidence or producing a false missing-manifest error. The cap bounds combined raw inventory and artifact snapshot bytes; decoded JSON, telemetry records and indexes add memory overhead. `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3 -m unittest -q test_bundle test_bundle_replay_process test_synthetic_bundle_fixture` passed 15 tests, covering configured fixture bounds, camera seeks, invalid limits, CLI rejection, oversize rejection and preservation of verified evidence. `git diff --check` passed. Full `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -q` ran 486 tests and failed 3 with 2 errors: two subprocess lifecycle tests and native-capture subprocess tests could not import `test_run_manifest`; two asset-provenance tests found four missing `node_modules/three` build inputs. These are checkout/environment issues outside replay. Only the synthetic fixture was available; no real large native bundle, actual memory profile, or exported-capture replay was validated. See [bundle integrity](bundle-integrity.md) and [native replay export](native-replay-export.md).

## Strict workstation browser repair (REPAIR-STRICT-WEBGL-UI-TEST, 2027-01-01)

Updated `tests/e2e/replay.test.mjs` to enter detailed evidence through the visible Logs and Policies navigation controls. The replay test now checks that the timeline, logs, investigation and comparison panels are visible before inspecting evidence, and that the workstation scene has a WebGL2 context. It retains the synthetic frame, alignment, comparison, native import and error assertions. No distributable web asset changed, so `scene/manifests/public-assets.json` required no hash update.

`npm ci` completed with zero reported vulnerabilities. `npm run build` passed and generated the static synthetic workstation. `node --test tests/web/*.test.mjs` passed 33 tests. The required `REPLAY_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' REPLAY_ARTIFACTS='/private/tmp/aerotrace-replay-repair' node --test tests/e2e/replay.test.mjs` did not reach page startup: Chrome aborted during launch while opening `/Users/pcg/Library/Application Support/Google/Chrome/Crashpad/settings.dat` with `Operation not permitted`. SwiftShader launch flags did not change the failure. No browser assertions ran and no screenshots were produced. Browser acceptance remains unverified until Chrome can launch with writable Crashpad state in this environment.

## Strict Chrome timeline navigation order (FIX-CHROME-DETAILED-TIMELINE-ORDER, 2027-01-01)

Moved the detailed timeline evidence assertion and synthetic failure-bookmark interaction after clicking visible Logs and confirming the detailed timeline and Logs destination are open. The later transport, settings/environment, camera reset, Policies, investigation and comparison interactions remain in the workstation test. Its strict WebGL2 context and renderer assertions are unchanged. `npm ci` restored the locked `three@0.180.0` dependency (the files were absent at first inspection); `npm run build` passed and published `dist/public`, `python3 scripts/validate_assets.py` reported 0 issues, `node --test --test-concurrency=1 tests/web/*.test.mjs` passed 33/33, and `node --check tests/e2e/replay.test.mjs` plus `git diff --check` passed. The unconstrained parallel web-suite attempt had one 404 in `public-build.test.mjs` while another test replaced the shared `dist/public`; the isolated test passed and the serial suite passed. The requested Chrome E2E was not run in this worker, per the restricted-session instruction. Run it from a normal interactive browser session with:

```sh
REPLAY_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' REPLAY_ARTIFACTS='/private/tmp/aerotrace-replay-repair' node --test tests/e2e/replay.test.mjs
```

Final browser acceptance, screenshot capture and measured WebGL2 canvas evidence remain next; no browser result is claimed here.
