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

## Evidence and limits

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
