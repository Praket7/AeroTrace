# Failed mission inspection usability evaluation (AT-197)

## Task and evidence boundary

Task: open the workstation, inspect a failed mission event, identify the cursor time, and determine which telemetry or causal evidence is available. The only available data for this task is the workstation's synthetic fixture. Its failure bookmarks are independent labels, not outcomes detected from a mission, and the timeline does not connect to a recorded run.

## Walkthrough finding and change

The task path is: open **Timeline**, choose **Failures**, select **Synthetic tracking loss** at 4.000 s, then read the cursor detail. The fixture has no down-position sample at 4.000 s. Before this change, the adjacent event list and cursor detail showed the failure label beside missing telemetry, but did not explain that the label had no source event or linked run. That left causal status ambiguous during failure inspection.

Added an always-visible note beside the event filters stating that failure bookmarks are illustrative labels, not detected outcomes, and have no linked cause or run data. Added the same task path and expected assertions to the Playwright walkthrough so the warning, seek time, and missing-data state are checked together.

## Verification and limitations

- `npm run build` passed; public asset provenance reported 0 issues.
- `node tests/browser/timeline.mjs` passed the focused timeline interaction checks, including event navigation and missing-sample handling.
- `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/aerotrace-playwright npm run test:replay-browser` built successfully, but the browser task could not launch Chromium in this restricted macOS process environment. Chromium exited with `bootstrap_check_in ... Permission denied (1100)`. The interactive walkthrough is therefore specified in the Playwright test but not claimed as completed in a browser.
- No real or recorded failed mission was available, so this is a synthetic fixture usability evaluation only. A follow-up evaluation needs a supported failed-run recording with linked event, telemetry, and policy evidence.
