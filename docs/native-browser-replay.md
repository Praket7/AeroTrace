# Native bundle browser replay

This browser path opens a completed native replay export from a local folder
picker. It does not upload bundle contents to the workstation server. The
browser checks `bundle.json`, verifies every listed artifact with SHA-256 one
artifact at a time, checks camera-index paths and byte sizes, and accepts
bounded `rgb8` frames with recorded width, height and row stride. Raw bytes are
not retained after verification; the browser keeps local `File` handles and
reads the selected frame when seeking. The visible import budget defaults to
1,024 MiB and can be set to 256, 1,024 or 2,048 MiB. Additional limits are
256 MiB per file, 8 MiB per metadata file, 32 MiB total metadata, and
16,777,216 pixels per image. Progress is shown during hash checks, and the
Cancel import button aborts validation. Unsupported encodings, invalid paths,
malformed JSON, missing files, budget overruns and hash mismatches are
reported. SHA-256 detects accidental corruption; it does not authenticate who
produced a bundle.

On the host with the private recording, export to a new directory outside the
repository:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/export_native_recording.py \
  /path/to/native-run-directory /path/to/new-replay-bundle
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/replay_bundle.py \
  /path/to/new-replay-bundle --max-bytes 67108864 --seek-ns 0
```

The replay CLI verifies the bundle before the browser import. Raise the export
and CLI limits on that host as needed, then choose a browser budget that covers
the exported bundle. The 1,024 MiB default accepts the local 777 MiB recording
used for verification. Keep private bundles outside the checkout.

Build the public allowlisted workstation, then start the loopback-only static
server:

```sh
npm run build
PYTHONDONTWRITEBYTECODE=1 python3 scripts/serve_replay.py --port 8766
```

Open `http://127.0.0.1:8766/web/` and choose **Import native replay** in the
workstation header. This opens the inspector, focuses its folder picker, and
exposes the inspector tab on narrow layouts. Choose **Import verified native
replay folder** and select the exported bundle directory. Seeking or playing the timeline
selects the latest camera frame at or before the cursor; playback range is set
from first to last camera timestamp. The inspector shows its source clock,
timestamp, frame ID and verification status. The server binds only to IPv4
loopback and serves the generated public allowlist, including the workstation
and its pinned Three.js files. It does not make the bundle path addressable
over HTTP.

The route smoke check on 2027-01-01 returned HTTP 200 for `/web/` and the
Three.js module, then HTTP 404 for `/package.json`, confirming that the
repository root is not served.

Native telemetry is selected only when its recorded mapping status is
`identity` and its declared clock matches the camera simulation clock. If a
PX4 boot-time record has no verified mapping, the inspector says so and leaves
position and velocity unavailable. No clock offset is inferred. The timeline's
position plot and event bookmarks remain synthetic fixtures; the header identifies this
mixed state. Observer geometry and policy-camera panes do not follow the
recorded camera cursor, and the displayed observer camera is not policy input.

The folder picker and file reads follow the browser [File API](https://www.w3.org/TR/FileAPI/);
artifact digests use the [Web Cryptography API](https://www.w3.org/TR/WebCryptoAPI/).
The existing native export uses Python's documented
[hashlib](https://docs.python.org/3/library/hashlib.html) SHA-256 implementation.

The primary workstation entry and its narrow viewport behavior are covered by
`tests/e2e/native-replay.test.mjs`, separately from the strict WebGL2
qualification in `tests/e2e/replay.test.mjs`. In the REPAIR-HIDDEN-NATIVE-IMPORT
checkout, the static build and focused frame/playback checks passed. The native
browser test could not start Chromium: the supplied headless shell exited with
`SIGTRAP` after macOS `bootstrap_check_in` returned permission denied. Thus the
new user path and responsive layout have browser assertions but no executed UI
pass from this environment; the strict 3D gate was not passed or waived.

Local verification on 2027-01-01 ran the production browser importer directly
against the private bundle on disk, without starting an HTTP server. It
verified 227 inventory artifacts, 267 camera frames and 214 telemetry samples
within the 1,024 MiB budget (777.4 MiB total). Focused fixtures cover budget
boundaries, cancellation, padded RGB8 decoding, index entries without explicit
stride, and telemetry timestamps in milliseconds against camera timestamps in
nanoseconds. This verifies the real recording's file shapes and hashes, but
does not establish interactive browser rendering or seeking. `npm run
test:replay-browser` was attempted, but Playwright could not launch because its
pinned Chromium executable is absent in this environment. Browser UI acceptance
therefore remains unverified.

## Native UI qualification rerun

Environment: macOS 27.3.0 (Darwin ARM64), Node v24.19.0, npm 11.17.0,
Playwright 1.58.2, installed Google Chrome 159.0.8154.113. `npm ci` completed
with no reported vulnerabilities. `npm run build` passed with zero public asset
provenance issues.

`npm run test:replay-browser` did not start the UI: Playwright requested
`chromium_headless_shell-1208`, which is absent. The cache has Chromium revision
1248 (Google Chrome for Testing 156.0.8078.4), which does not match the pinned
Playwright revision. `REPLAY_BROWSER_CHANNEL=chrome npm run
test:replay-browser` launched installed Chrome, but it exited with SIGABRT
before creating a page; Playwright cleanup also reported `kill EPERM`. A
`npx playwright install chromium` attempt yielded no output for about 45 seconds
and was interrupted. No browser interaction or screenshot was produced.

The checked-in E2E case includes local folder import, native RGB8 canvas pixel
checks with padded row stride, seeks, playback and telemetry with an unavailable
clock mapping. Those assertions were not executed in this environment. Browser
progress and cancellation are not currently asserted by that E2E case. The
previous local direct importer verification recorded above is not browser UI
evidence. Native replay UI acceptance remains open; rerun the documented
Playwright install and `npm run test:replay-browser` on a host where the pinned
headless browser can launch, then capture the generated screenshots.

## Native E2E synchronization repair

On 2027-01-01, moved the E2E's deterministic 120 ms Web Crypto digest delay to
`page.addInitScript` before navigation. This ensures the hook exists before the
native replay module is evaluated, so the existing progress and cancellation
assertions observe the intended in-flight verification state. The assertions
remain strict and use status-based waits without fixed sleeps.

`npm ci` and `npm run build` passed. The focused
`node --test tests/web/native-replay.test.mjs` passed (5 tests). The requested
Chromium command,
`REPLAY_BROWSER_EXECUTABLE=/Users/pcg/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell REPLAY_ARTIFACTS=/Users/pcg/Projects/AeroTrace-ops/native/browser-qualification node --test tests/e2e/native-replay.test.mjs`,
could not create a page: the supplied headless shell exited with `SIGTRAP` at
macOS `bootstrap_check_in` (`Permission denied (1100)`). No UI assertions ran and
no screenshots were produced, so import, pixel, seek, playback, telemetry and
return behavior remain unqualified by Chromium in this run. The separate strict
WebGL2 replay gate was not run or waived.

## Async frame readiness repair

The native replay status distinguishes SHA-256 bundle verification from
displaying the selected frame. The camera pane reports a loading state while
its file bytes are read. A seek or return that supersedes an in-flight read
prevents that stale result (or its error) from changing the current display.
The native E2E waits for the intended frame ID and canvas pixel together,
including rapid seeks, before checking results or taking playback screenshots.

Verification on 2027-01-01:

- `npm ci` completed; npm reported zero vulnerabilities.
- `npm run build` passed with zero public asset provenance issues.
- `node --test tests/web/native-replay.test.mjs` passed (5 tests).
- The requested cached Chromium command failed during browser startup before
  creating a page: macOS `bootstrap_check_in` returned permission denied
  (1100), and the process exited with `SIGTRAP`. Installed Chrome was also
  attempted and exited with `SIGABRT` before page creation. No native E2E UI
  assertions ran and no screenshots were captured. Playback and return remain
  unqualified by an executed browser run.
- This native canvas replay test does not use WebGL. The separate strict WebGL2
  qualification remains separate and was not run or waived.

## Same-folder reimport after cancel (2027-01-02)

GitHub browser CI run [53342002691](https://github.com/Praket7/AeroTrace/actions/runs/53342002691)
failed in `native-replay` and `replay` when Playwright selected the same folder
after cancelling validation. Chromium does not emit another `change` event for
an unchanged `webkitdirectory` value. The cancel handler now aborts the current
validation and clears the picker value, allowing a same-folder selection to
start a fresh import. Existing controller-identity checks still prevent a
cancelled validation from replacing the result of a newer import. Both E2E
paths assert that cancel clears the picker before reselecting the same folder;
the native test also holds an in-flight digest across cancellation.

Verification on 2027-01-02 with Node v24.19.0, npm 11.17.0, Playwright 1.58.2
and `REPLAY_BROWSER_EXECUTABLE=/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`:

- `npm run build:vercel` passed, including the public asset provenance gate.
- `node --test` passed all 69 discovered Node tests, including the native
  replay and strict replay Playwright E2E cases in Chrome.
- `node tests/browser/workstation.cjs` passed at 1440, 1024, 768, 390 and
  320 px.
- `git diff --check` passed.

These are local browser and synthetic workstation checks. This records the
hosted failure and its regression coverage; it is not a claim that the hosted
run was rerun or that a deployment occurred.

## Strict workstation replay E2E navigation repair

On 2027-01-01, the strict workstation E2E was repaired to seek to zero before
asserting the initial investigation time, open the visible **Import native
replay** entry before using the folder picker and cancel control, and wait for
the selected native frame to reach the displayed state before checking pixels.
The existing WebGL2, replay, and behavioral assertions remain in place.

- `npm ci` completed with zero reported vulnerabilities.
- `npm run build` passed; public asset provenance reported zero issues.
- `node --check tests/e2e/replay.test.mjs` passed.
- Browser execution of `tests/e2e/replay.test.mjs` was not run in this
  restricted worker. Chrome is installed, but the LaunchAgent executor cannot
  register GUI or headless Chrome processes here. The strict WebGL2 browser
  check remains blocked pending a normal interactive browser session; it has
  not been waived or represented as passed.
