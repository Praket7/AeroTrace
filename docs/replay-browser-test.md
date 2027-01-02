# Replay browser test

AT-077 is incomplete. The browser test targets the existing **synthetic fixture**, not a recorded run. It checks seeking to an exact fixture frame pair and a missing-frame event, then shared and independent comparison cursors. It captures full-page images at those states and a failure screenshot if a page exists; browser exceptions and failed requests fail the test. The test records the absent recorded replay camera selector as a TODO: original and delivered images are shown together, and neither the observer nor fixed policy camera follows the cursor. A passing fixture test cannot establish synchronization, recorded frame identity, or visual acceptance in PRD sections 12 and 26.

Run on a machine that permits local HTTP binding and headless browser processes:

```sh
npm ci
npx playwright install chromium
npm run test:replay-browser
```

Artifacts are written to ignored `test-results/replay/`, or to the directory named by `REPLAY_ARTIFACTS`. Save the test output alongside screenshots when reporting results. Optional `REPLAY_BROWSER_CHANNEL=chrome` uses an installed Chrome. Playwright documents its [version-specific browser installation](https://playwright.dev/docs/browsers) and [full-page screenshots](https://playwright.dev/docs/screenshots). Screenshots are diagnostic evidence, not a motion or fidelity review.

Evidence at 2027-01-01 08:23 UTC: `npm run build` passed; `node --test tests/web/investigation.test.mjs tests/web/comparison.test.mjs` passed four tests; `node tests/browser/playback.mjs` passed. The browser test initially failed because Playwright's matching Chromium binary was absent. A retry using installed Chrome bound the local server but Chrome exited with SIGABRT before opening a page; Playwright also reported `kill EPERM` during cleanup. No browser interaction or screenshot was captured. The cause of the abort was not established. Next: run the test on a suitable host, inspect its screenshots and failures, then replace the TODO with a real camera selection test when recorded replay integration exists.

## Split browser qualification

Native replay UI qualification is isolated in `tests/e2e/native-replay.test.mjs`. It serves the real workstation DOM and native replay modules while omitting only `studio.mjs`, so native folder import, RGB8 pixels, seek, play, progress, cancellation and unmapped telemetry do not depend on WebGL. Diagnostic screenshots go to `/private/tmp/aerotrace-replay-evidence` by default (override with `REPLAY_ARTIFACTS`); they are never stored in git. The separate `tests/e2e/replay.test.mjs` keeps the synthetic 3D/fixture qualification and fails with an explicit WebGL2 renderer requirement when the scene reports unsupported.

Capability requirements: native qualification needs a headless Chromium that can launch and a 2D canvas. 3D qualification additionally needs WebGL2 (hardware or a working software renderer). An unsupported WebGL renderer is a failed 3D gate; native success must never be counted as 3D success.

Exact focused commands:

```sh
npm ci
npm run build
REPLAY_BROWSER_EXECUTABLE=/Users/pcg/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell REPLAY_ARTIFACTS=/private/tmp/aerotrace-replay-evidence node --test tests/e2e/native-replay.test.mjs
REPLAY_BROWSER_EXECUTABLE=/Users/pcg/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell REPLAY_ARTIFACTS=/private/tmp/aerotrace-replay-evidence node --test tests/e2e/replay.test.mjs
```

At 2027-01-01, `npm ci`, `npm run build`, `node --test tests/web/*.test.mjs` (26 passed), `node --check tests/e2e/native-replay.test.mjs` and `git diff --check` passed. The native browser command was attempted with the cached executable; Chromium aborted before page creation with `bootstrap_check_in org.chromium.Chromium.MachPortRendezvousServer... Permission denied (1100)`, followed by `SIGTRAP` and cleanup `kill EPERM`. Thus no native UI assertion or screenshot was produced. The strict 3D browser command was not run after that same launch blocker; no 3D result is claimed. Retry both commands on a host that permits this Chromium executable to start. Browser assertions and screenshot review remain open.

Cancel determinism repair on 2027-01-01: cancellation now reports `Import cancelled.` immediately, and an import's completion or failure handler cannot update the status after a newer import replaces it. The native browser test installs a controllable SHA-256 barrier before navigation, holds the first verification, cancels, completes a second import, releases the first digest, then checks that the verified status remains. It also checks the cancel button is enabled during verification, decoded RGB pixels, seeking, playback, unmapped telemetry and return to fixture view. `npm ci --ignore-scripts`, `npm run build`, `node --test tests/web/native-replay.test.mjs` (5 passed), `python3 scripts/validate_assets.py` (0 issues) and `git diff --check` passed. The native browser command with the specified cached executable was attempted, but Chromium exited before page creation with Mach rendezvous `Permission denied (1100)` and `SIGTRAP`; no screenshots or browser assertions were produced. Retry the exact native browser command above on a host that allows the cached Chromium process to start. The separate strict WebGL qualification was not run.

NATIVE-004 rerun on 2027-01-01: `npm ci` completed and `npm run test:replay-browser` built the synthetic workstation, then failed because the Playwright 1.58.2 Chromium headless-shell executable was absent. `npx playwright install chromium` did not complete and was interrupted; no browser test interaction or screenshot was produced. The recorded-camera TODO remains open. These fixture-only checks do not satisfy native mission replay acceptance.

Frame-state race repair on 2027-01-01: the native E2E test now holds the first native frame read before asserting `Loading verified replay frame`, then changes the seek, releases the read, and waits for the selected frame ID and decoded RGB pixel. Playback still waits for the second frame ID and pixel; rapid seek waits for the final selected frame; return waits for fixture source, hidden canvas and cleared frame ID. `npm ci`, `npm run build` (0 provenance issues), `PYTHONPATH=tests:. python3 -m unittest discover -s tests -p 'test_*.py'` (486 passed, 6 skipped), `node --test tests/web/*.test.mjs` (26 passed), `node --check tests/e2e/native-replay.test.mjs` and `git diff --check` passed. The native E2E command using the requested cached Chromium executable was attempted after the build, but Chromium failed before page creation with Mach rendezvous `Permission denied (1100)` and `SIGTRAP`; no browser assertions or screenshots ran. Retry that native command on a host where the cached Chromium process can start. Strict WebGL qualification remains separate and unrun.

Browser launch/navigation repair attempt on 2027-01-02 01:40 UTC: `npm ci` completed (4 packages, no reported vulnerabilities). `npm run test:replay-browser` now accepts `REPLAY_BROWSER_EXECUTABLE` while retaining the pinned Playwright default, waits for `DOMContentLoaded` and the explicit scene-ready status instead of `networkidle`, records console errors and failed/HTTP error requests, and exercises import progress and cancellation. The focused native replay suite passed 5/5. The page-level run used cached `chrome-headless-shell` version `Google Chrome for Testing 156.0.8078.4`, but Chromium terminated before creating a page: `bootstrap_check_in org.chromium.Chromium.MachPortRendezvousServer... Permission denied (1100)` (SIGTRAP). Therefore no browser assertions or screenshots ran; the `networkidle` diagnosis and behavior remain unverified in a page. Artifacts were directed to `/private/tmp/aerotrace-replay-evidence` and none were produced. Rerun this command on a host where the cached browser can start:

```sh
REPLAY_BROWSER_EXECUTABLE=/Users/pcg/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell REPLAY_ARTIFACTS=/private/tmp/aerotrace-replay-evidence npm run test:replay-browser
```
