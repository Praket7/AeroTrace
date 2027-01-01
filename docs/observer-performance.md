# Observer performance measurement (AT-160)

The browser benchmark is available in `tests/e2e/observer-performance.test.mjs`. After installing the locked npm dependencies and Playwright Chromium, run:

```sh
node --test tests/e2e/observer-performance.test.mjs
```

It opens the synthetic observer at 1440×900 CSS pixels and device scale factor 1, uses SwiftShader, and activates the existing 30-sample frame-cost action (five warm-up frames). The saved JSON includes UTC capture time, viewport, pixel ratio, median and p95 wall time, Three.js renderer counters, mesh/vertex/index counts, and browser resource transfer/decoded byte counts. Set `PERF_BROWSER_CHANNEL=chrome` to select an installed Chrome channel. Compare repeated runs on the same browser, machine, quality preset and viewport; software rendering results are not representative of physical GPU performance.

The frame measurement deliberately calls WebGL `finish()` before and after rendering, so it measures a synchronized/stalled render cost rather than normal interactive frame cadence. `finish()` waits for previously queued graphics commands and can slow a render loop ([MDN WebGLRenderingContext.finish](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/finish)). Renderer counters follow Three.js `WebGLRenderer.info` ([Three.js WebGLRenderer](https://threejs.org/docs/pages/WebGLRenderer.html)). These counters are not a GPU memory byte budget.

## Evidence and limitations

At 2027-01-01 UTC, the source scene JSON is 43,491 bytes and declares 154 scene objects; the observer's procedural box geometry means that object count is not a rendered mesh or vertex measurement. The source concrete swatch PNG is 10,539 bytes, but the observer loads it and downsamples it to the selected preset in a canvas. These are source-file sizes, not browser transfer totals.

No browser frame, renderer counter or transfer measurement was obtained on this checkout. Playwright's managed Chromium executable is absent. Trying the installed Google Chrome channel also aborted during headless launch with SIGABRT. The installed checkout has no `node_modules/three`, so the browser entry point cannot load its import map either. No frame-time budget threshold is asserted from these failures or from static file sizes. Install project dependencies and a supported Playwright browser, then rerun the command on target hardware before setting a release budget. No recorded or physical rendering is represented here.
