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

NATIVE-004 rerun on 2027-01-01: `npm ci` completed and `npm run test:replay-browser` built the synthetic workstation, then failed because the Playwright 1.58.2 Chromium headless-shell executable was absent. `npx playwright install chromium` did not complete and was interrupted; no browser test interaction or screenshot was produced. The recorded-camera TODO remains open. These fixture-only checks do not satisfy native mission replay acceptance.

Browser launch/navigation repair attempt on 2027-01-02 01:40 UTC: `npm ci` completed (4 packages, no reported vulnerabilities). `npm run test:replay-browser` now accepts `REPLAY_BROWSER_EXECUTABLE` while retaining the pinned Playwright default, waits for `DOMContentLoaded` and the explicit scene-ready status instead of `networkidle`, records console errors and failed/HTTP error requests, and exercises import progress and cancellation. The focused native replay suite passed 5/5. The page-level run used cached `chrome-headless-shell` version `Google Chrome for Testing 156.0.8078.4`, but Chromium terminated before creating a page: `bootstrap_check_in org.chromium.Chromium.MachPortRendezvousServer... Permission denied (1100)` (SIGTRAP). Therefore no browser assertions or screenshots ran; the `networkidle` diagnosis and behavior remain unverified in a page. Artifacts were directed to `/private/tmp/aerotrace-replay-evidence` and none were produced. Rerun this command on a host where the cached browser can start:

```sh
REPLAY_BROWSER_EXECUTABLE=/Users/pcg/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell REPLAY_ARTIFACTS=/private/tmp/aerotrace-replay-evidence npm run test:replay-browser
```
