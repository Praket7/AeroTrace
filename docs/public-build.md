# Static public build (AT-074)

`npm ci` installs the pinned Three.js dependency; `npm run build` copies the
workstation and its explicitly listed local runtime assets into `dist/public`.
Serve that directory over HTTP, for example `python3 -m http.server 8000
--directory dist/public`, and open `http://localhost:8000/web/`. The same layout
works under a URL prefix. The build contains the Three.js MIT license. It makes
no simulator or control-endpoint request. This is a synthetic workstation, not
a recorded flight: the playback cursor does not drive the observer or camera.
It does not satisfy the public recorded-replay release gate.

The build copies files rather than introducing a bundler, preserving the source
URLs and limiting the release to the scene, fixtures and modules already used.
[`npm ci`](https://docs.npmjs.com/cli/v11/commands/npm-ci/) installs from the
lockfile. Fetch responses must be checked for unsuccessful HTTP status codes;
[MDN documents](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)
that a 404 does not itself reject the fetch promise. Scene and fixture loaders
check the response and show unavailable states. A failed observer module load
also replaces its loading message.

The root package is versioned as `0.1.0` and declares Node `24.19.0` and npm
`11.17.0`; Netlify pins the Node version as well. Direct package versions are
exact in both `package.json` and `package-lock.json`. A successful build writes
`dist/public/build-manifest.json` (schema version 1), listing the release and
toolchain versions plus sorted paths, byte lengths and SHA-256 hashes for all
other output files. The manifest intentionally has no build timestamp, so
identical output files and declared versions yield identical manifest bytes.
The build checks the actual Node and npm versions before asset validation. The
hashes identify bytes; they do not authenticate the source, dependencies, or
build host.

Each build now creates a unique staging directory beside `dist/public`. Asset
generation, the unchanged provenance gate, the privacy scan and build-manifest
creation all finish there before publication. A per-output exclusive lock
serializes builds. After validation, the builder moves the previous output to
a uniquely named sibling backup and promotes the staged directory; if promotion
fails, it restores the backup. Generation or validation failures leave the
previous `dist/public` untouched. Staging, backup and lock cleanup is limited to
paths created for this output, and a symlink at `dist/public` is rejected.
Regression coverage is in `tests/web/transactional-public-output.test.mjs`.

## Evidence and limits

### Public landing and hosted calibration follow up (2027-01-02)

The README records the hosted workstation URL and synthetic preview URL.
Hosted calibration is optional and shown only when fresh Gazebo camera_info
matches the published image topic, coordinate frame and dimensions. The
publisher scales the pinhole matrix to the resized JPEG dimensions. Camera
intrinsics do not register Gazebo world coordinates to PX4 local NED.

The courtyard renderer adds a facade scupper grate, instanced fasteners and
restrained seeded slab-edge wear. It reuses existing licensed textures and
keeps dimensions in metres. These details improve local visual density but do
not establish photorealism or measured site fidelity. No deployment occurred
in this work block.

### AT-183 asset provenance repair (2027-01-01)

`scene/manifests/public-assets.json` is the public build inventory and explicit
copy allowlist. It records all 28 files recursively copied from `web/` and all
25 individually copied files, including source, license, redistribution status
and current SHA-256. The validator rejects unlisted files inside recursive
build inputs, missing or unknown licenses, unconfirmed redistribution, and
modified bytes. The build consumes the same manifest for its explicit copy
list, so adding a copied file without provenance fails before output is
replaced.

The courtyard SDF generator check passed against the checked-in source before
its stale historical digest was refreshed. The service-yard and low-sun SDF
files are not public build inputs; their browser JSON counterparts are generated
from the scene manifests. The nine Poly Haven maps retain the source URLs,
CC0 scope, processed-output hashes and source hashes where supplied by
`scene/reference-materials/manifest.json`. Poly Haven states the asset license
at [Poly Haven license](https://polyhaven.com/en/license); the Three.js source
and its copied license are recorded at the [Three.js r180 source](https://github.com/mrdoob/three.js/tree/r180).

The three generated concept PNGs in `docs/visual-references/` remain internal
reference material because redistribution is unverified. The CPU texture audit
images in `scene/fixtures/texture-audit/` and Gazebo SDF authoring outputs are
also excluded from this public build. The exclusion list is in the public asset
manifest. It is not a claim that those excluded files are distributable.

Commands run in this checkout:

```text
npm ci                                      # passed; lockfile install
python3 scripts/validate_assets.py          # passed; 0 issues
python3 -m unittest tests.test_asset_provenance tests.test_texture_audit  # passed; 9 tests
python3 scripts/build_scene.py --check      # passed
python3 scripts/build_calibration.py --check # passed
python3 scripts/build_material_swatches.py --check # passed
npm run build                               # passed; dist/public created
```

An additional combined run including `tests.test_service_yard` exposed an
existing failure in that test's `invalid Gazebo validation camera` fixture.
It is outside this provenance repair; no service-yard implementation or test
was changed. The texture audit tests pass but emit NumPy divide-by-zero and
overflow warnings for rays outside their fixture planes. This repair does not
claim browser rendering or physical simulator validation.

### AT-186 deployment reproducibility (2027-01-01)

Pinned the package release to `0.1.0`, Node to `24.19.0`, npm to `11.17.0`,
and direct npm dependencies to exact versions in both package files. The
versioned manifest implementation is covered by
`node --test tests/web/build-manifest.test.mjs` (1 passed): it checks stable
repeat output, sorted paths, recorded sizes and hashes, and a changed-file hash
change. A clean dependency install, `npm ci --ignore-scripts --no-audit
--no-fund --cache /tmp/aerotrace-at186-npm`, succeeded under Node v24.19.0 and
npm 11.17.0.

`npm run build` did not produce an artifact: the pre-copy provenance gate
reported 27 existing findings (a courtyard SDF hash mismatch, unapproved or
unconfirmed redistribution for three visual-reference images, and missing
provenance for 20 scene assets). Consequently, no built manifest or deployment
artifact was inspected, and no deployment was published. Resolve the asset
findings before claiming an end-to-end reproducible static deployment. npm
documents that `npm ci` uses the lockfile and fails when the package manifest
does not match it ([official npm documentation](https://docs.npmjs.com/cli/v11/commands/npm-ci/));
Netlify's checked-in config selects the Node version and publish directory
([official Netlify build configuration](https://docs.netlify.com/build/configure-builds/overview/)).

### AT-183 public build verification (2027-01-01)

With Node v24.19.0 and npm 11.17.0, `npm run build` stopped in
`scripts/validate_assets.py` before creating or replacing `dist/public`.
The current inventory reports 27 findings: one SHA-256 mismatch for
`scene/worlds/courtyard.sdf`, six missing/unapproved license or redistribution
findings for the three visual-reference boards, and 20 missing provenance
records for scene assets. This matches the intentional fail-closed gate; no
static artifact was produced. The focused checks
`python3 -m unittest tests.test_asset_provenance` (5 passed) and
`node --test tests/web/demo.test.mjs` (2 passed) passed. They verify the
provenance validator/gate behavior and demo fixture parsing, not a successful
public build.

Playwright and its Chromium executable are installed in the workstation, but
there is no `dist/public` artifact to serve. Therefore this attempt did not
inspect rendered assets, browser network requests, offline behavior, broken
asset UI, or browser interaction. No download size, runtime performance, or
visitor behavior is claimed. Resolve the listed provenance findings, then
build and inspect the resulting artifact in Chromium with network logging and
offline reload checks.

On 2027-01-01 UTC, `npm ci --cache /tmp/aerotrace-at074-npm-cache` and
`npm run build` succeeded. The generated directory contained 25 files totaling
2,250,894 bytes uncompressed; this is an inventory, not a measured browser
transfer or performance profile. `node --test tests/web/*.test.mjs
tests/browser/observer-quality.mjs tests/browser/observer-scene.mjs
tests/browser/panel-controls.cjs tests/browser/playback.mjs
tests/browser/policy-camera.mjs tests/browser/scene-hierarchy.mjs
tests/browser/telemetry-inspector.mjs tests/browser/timeline.mjs` passed
13 tests. The build test serves the output at a URL prefix, fetches its listed
assets, injects a scene 404, and exercises the hierarchy and observer failure
messages in Node. It starts no PX4 process. The observer test executes the
identical source module using Node's installed Three.js resolution, not the
browser's import map.

A broader `node --test tests/web/*.test.mjs tests/browser/*.mjs
tests/browser/*.cjs` attempt could not run the graphical workstation check:
Playwright's Chromium executable was absent. A browser rendering and actual
module-load failure check, accessibility review, runtime network inspection,
and frame-rate profiling remain open. Next, run the built output in a supported
browser with PX4 stopped, verify the missing-module and missing-fixture UI,
and replace the synthetic fixtures with an integrated recorded replay before
claiming the release gate. Linked evidence documents are included, but links
inside those documents are not a complete offline documentation site.

## Synthetic walkthrough (AT-075)

The built `/web/demo.html` offers a guided, simulator-free synthetic fixture:
play or scrub four baseline positions, orbit the simplified observer, inspect a
static illustrative RGB image, and compare the baseline and perturbed fixture
with shared or independent cursors. Positions are hand-authored in local NED
metres and converted to the observer's ENU coordinates; the image is a separate
4 × 3 synthetic fixture, not an observed or delivered policy frame. The delay,
outcomes and comparison values are invented examples, not experimental evidence.
No recording or physical validation is claimed. The walkthrough does not meet the
PRD's prerecorded-flight release gate; an integrated recorded bundle with
synchronized camera data remains necessary.

On 2027-01-01 UTC, `npm ci --offline` failed because the Three.js tarball was not
in the default cache; `npm ci --cache /tmp/aerotrace-at075-npm` and `npm run
build` succeeded. `node --test tests/web/*.test.mjs
 tests/browser/observer-quality.mjs tests/browser/observer-scene.mjs
 tests/browser/panel-controls.cjs tests/browser/playback.mjs
 tests/browser/policy-camera.mjs tests/browser/scene-hierarchy.mjs
 tests/browser/telemetry-inspector.mjs tests/browser/timeline.mjs` passed 13
tests, including the static server and existing comparison and scene checks.
A local static server started, but a headless Chrome `--dump-dom` attempt
exited 134 without output in this environment. Actual browser rendering,
interaction, runtime network inspection and visitor access on a published host
remain unverified. Next validate those on a browser-capable host, then replace
the fixture with an actual recorded, timestamp-aligned bundle before claiming
the public replay gate. Building requires npm locally; visitors to a hosted
build do not need PX4 or npm.
`node --test tests/web/demo.test.mjs` also passed the exact-sample selection and
NED-to-ENU conversion check after the walkthrough was added.

## Static hosting configuration (AT-076)

`netlify.toml` configures a Netlify static build with Node 24.19.0,
`npm run build`, `dist/public` as the publish directory, and a temporary root
redirect to `/web/`. Netlify installs dependencies for a linked repository;
for a reproducible local build use Node 24.19.0 and run:

```sh
npm ci
npm run build
node --test tests/web/*.test.mjs
python3 -m http.server 8000 --directory dist/public
```

Open `http://localhost:8000/web/` or `/web/demo.html`; Python's server does not
apply the Netlify redirect. To deploy, link the repository to a Netlify site
and use the checked-in build settings; no site has been published as part of
this work. Netlify documents its [build command and publish directory](https://docs.netlify.com/build/configure-builds/overview/) and [file-based configuration](https://docs.netlify.com/build/configure-builds/file-based-configuration/).
Only the generated publish directory is deployed. The configuration declares
no functions, proxy or control endpoint; the current application fetches local
fixture and scene paths. Site-level settings or additional host configuration
could change that boundary and should be reviewed before publishing.

## Public privacy scan (AT-184, partial; 2027-01-01)

The build scans every file under `dist/public` after copying and fails on
credential-like assignments, common private workstation paths, global/GPS
coordinate field names, selected identifying metadata keys, and readable GPS
EXIF strings. Constructed fixtures exercise each category and a clean
synthetic local-NED fixture. This is a heuristic text scan: it cannot prove
absence of unknown aliases, values embedded in prose, encoded or encrypted
secrets, binary metadata that does not decode as readable text, or identity
inferred by combining fields. The scan runs only after the provenance gate and
after the output has been copied, so a failed scan may leave an unapproved
`dist/public`; do not publish it. No real distributable was produced or scanned
in this increment because the existing asset-provenance gate reports 27
findings. Evidence: `node --test tests/web/public-privacy.test.mjs`.

### ATOMIC-PUBLIC-BUILD-OUTPUT (2027-01-01)

The privacy scan now runs against the complete sibling staging tree, together
with manifest generation, before replacing `dist/public`. The previous
successful output remains available when provenance, generation or privacy
validation fails. Builds are serialized with an exclusive sibling lock; a
symlink at the owned publication path is rejected. The transaction regression
tests use isolated temporary directories and cover generation and validation
failures, successful replacement and cleanup, and symlink protection.

On 2027-01-01 UTC, with Node v24.19.0 and npm 11.17.0, `npm ci --cache
/tmp/aerotrace-at076-npm`, `npm run build`, and `node --test
tests/web/*.test.mjs` succeeded (6 tests). The HTTP test served the generated
artifact under a URL prefix and fetched its listed assets, without starting
PX4. Two successive builds had identical SHA-256 inventories for all 28 files.
This verifies repeatability in the same environment, not across platforms.
The local HTTP server does not emulate Netlify redirects or build settings;
Netlify deployment and actual browser rendering, interactions, and runtime
network inspection have not been verified. The output remains synthetic and
does not satisfy the recorded-replay release gate. Next, validate the deployed
site and browser network activity, and integrate a recorded replay.

### REPAIR-WEB-PACKAGE contract repair (2027-01-01)

`docs/public-demo-bundle.md` is part of the public package: it specifies the
local recorded-input JSON contract, its provenance and rights declarations, and
the limits of what the demo displays. It contains no local linked resources.
Added it to `scene/manifests/public-assets.json` as repository-authored MIT
content with redistribution permitted and a recorded SHA-256. The build still
uses the same fail-closed provenance validator and manifest-backed copy list.

Fresh install and package checks on Node v24.19.0 / npm 11.17.0:

- `npm ci --no-audit --no-fund --cache /tmp/aerotrace-repair-web-package-npm` — passed; npm printed its pending `fsevents` install-script approval notice.
- `npm run build` — passed; public provenance reported 0 issues and `dist/public` was produced.
- `node --test tests/web/*.test.mjs` — passed, 21 tests, 0 failures.
- `python3 -m unittest discover -s tests` — 393 tests ran; 391 passed and 2 errored in `test_recording_lifecycle.RecordingLifecycleTests.test_crash_during_finalization_recovers_as_interrupted` and `test_process_interruption_preserves_events_and_recovers_manifest`. Both errors occur in subprocess-based interruption coverage; the Python suite is not fully green. Texture-audit tests also emit NumPy divide/overflow/invalid warnings for fixture rays.

The package repair does not resolve those Python lifecycle errors or establish
browser rendering, live simulation, or recorded-flight validation.

### REPAIR-CI-HASHES hosted verification (2027-01-01)

The three public browser-scene SHA-256 records in
`scene/manifests/public-assets.json` were refreshed from the checked-in
canonical generator outputs (`courtyard-low-sun.json`, `courtyard.json`, and
`service-yard.json`). `python3 scripts/build_scene.py --check` and
`python3 scripts/build_scene.py --service-yard --check` confirmed the generated
files match their source manifests; the provenance gate then reported 0 issues.
The change did not weaken validation or modify generated scene content.

On Node v24.19.0 / npm 11.17.0, `npm ci --ignore-scripts --no-audit
--no-fund`, `python3 scripts/validate_assets.py`, `npm run build`, and
`node --test tests/web/*.test.mjs` passed (21 web tests). The full Python suite
passed locally with pinned `requirements-test.txt` dependencies in a temporary
virtual environment: 436 tests passed, 6 skipped. The available local Python
was 3.10.18; CI uses Python 3.11.

GitHub Checks run [53207198228](https://github.com/Praket7/AeroTrace/actions/runs/53207198228)
for commit `4ecd1085e961164030fb823364fbc5ce9c69588f` completed successfully:
`fast-unit` and `scene-determinism` passed on Ubuntu and macOS. Browser,
real-data, and native-integration jobs were skipped by their configured
conditions. The earlier failure [53206630016](https://github.com/Praket7/AeroTrace/actions/runs/53206630016)
was for the preceding commit and is historical. This verifies CI and build
input provenance; it does not establish browser rendering, deployment, or
physical validation.

### FIX-PUBLIC-DEMO-MODULE-SIDE-EFFECT (2027-01-01)

`web/comparison.mjs` now exports comparison fixture and mount functions without
mounting on import. The workstation entrypoint explicitly mounts comparisons;
the public demo can import the fixture without looking for workstation-only
controls. Updated public asset hashes for `web/comparison.mjs` and
`web/index.html`.

Added a Playwright regression for `/web/demo.html` that imports a local labeled
synthetic recording, selects its second local-NED sample, rejects malformed
JSON and checks browser errors. `node --test tests/web/demo.test.mjs` passed
(4 tests); `python3 scripts/validate_assets.py` passed (0 issues);
`npm run build` passed; `node --test tests/web/*.test.mjs` passed (33 tests),
and `python3 -m unittest -q tests.test_asset_provenance` passed (6 tests).
`python3 -m unittest discover -s tests -q` was attempted but an existing test
child process failed importing `test_run_manifest`; the broader suite was
stopped and is not counted as passing.
The browser regression could not run in this environment: Playwright's default
Chromium revision was absent, and the available local Chromium headless shell
exited before launch with macOS `MachPortRendezvousServer` permission denied.
No browser interaction result is claimed. Hosted GitHub Checks run
[53245543748](https://github.com/Praket7/AeroTrace/actions/runs/53245543748)
remained queued at the final check and are not yet verified.

### SYNTHETIC-MISSION-DEMO (2027-01-02)

The landing CTA opens a deterministic 36 second synthetic mission in the
existing courtyard workstation. Its authored trajectory drives the observer
vehicle, downward camera pose, displayed position and velocity, phase label
and plot. The URL mode does not start the hosted live poller. The mission is
not PX4, Gazebo or policy execution. Reduced motion leaves the mission paused
until the user starts it.

`node --test tests/web/demo-mission.test.mjs tests/web/hosted-live.test.mjs
tests/web/demo.test.mjs` passed (7 tests). `npm run build` passed with 0 public
asset provenance issues. The courtyard, demo-run and advanced-tools screenshots
were captured and are included in `docs/screenshots/`. The Playwright Chromium
binary was absent, and launching the installed system Chrome through Playwright
failed before page load; no browser interaction or rendered-page check is
claimed from that attempt.
