# Workstation shell

AT-031 adds a static, disconnected browser shell at `web/index.html`. It contains scene navigation, a dominant observer region, a policy camera and telemetry inspector, and a timeline. The scene hierarchy is illustrative; no displayed value is a simulator observation. The observer and policy camera have separate missing-data states. A separate synthetic playback cursor is available; no recording loader or simulator transport is connected. See [playback transport](playback-transport.md). No replay or live integration gate is claimed.

The desktop grid targets 18/59/23 percent for navigation, observer, and inspector. At widths up to 850 CSS pixels, disclosure buttons expose one supporting panel at a time while retaining the observer and timeline. The layout uses [CSS media queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/Using); the buttons expose their state with [`aria-expanded` and `aria-controls`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-expanded). Native buttons provide keyboard activation. There is no animation.

## Checks and limitations

- `node tests/browser/panel-controls.cjs`: passed; exercises disclosure state transitions using a small DOM stand-in. This does not render CSS or establish browser accessibility.
- `python3 -m unittest discover -s tests -q`: passed, 100 tests. The preflight failure messages are expected negative-test output.
- `node tests/browser/workstation.cjs`: could not run in the restricted execution environment. Chrome exited with SIGABRT during launch; a separate Playwright WebKit launch also aborted. No screenshot or rendered desktop/narrow acceptance is claimed. The browser test needs Playwright and a Chromium installation; set `CHROME_PATH` if necessary. It checks desktop panel order and width, narrow collapse and controls, and horizontal overflow at 1440 × 900 and 390 × 844, and writes screenshots to `/tmp`.
- The Impeccable detector ran in degraded regex mode because its HTML parser modules were unavailable. Its em-dash warning reflects missing-data placeholders; it did not evaluate contrast or computed layout.

Next: run the browser check and inspect both screenshots at 100% on a host where browser launch is permitted, including keyboard focus and narrow open-panel states. Integrate actual observer, delivered camera, telemetry, and recording data in later work; connect playback to a supported recorded data source. The broader PRD visual and live integration acceptance gates remain open.
