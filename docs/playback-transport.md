# Synthetic playback transport

The workstation exposes a synthetic 0–10 s simulation-time cursor, initially paused. Play/pause advances it using elapsed browser monotonic time at 0.5×, 1×, 2× or 4×. Step pauses and advances 0.1 s; seeking clamps to the fixture bounds. Playback stops at the end; seek back to resume. The range control supports native keyboard seeking, and outside controls Space toggles playback, Right arrow steps, and Home/End seek to bounds. Controls use native buttons, a select and a range input; their keyboard behavior follows the browser's native controls ([HTML input specification](https://html.spec.whatwg.org/multipage/input.html#range-state-(type=range))). Elapsed time uses the browser's monotonic [performance clock](https://www.w3.org/TR/hr-time-3/#sec-monotonic-clock).

This is a synthetic transport fixture, not a recording player or live simulation. It does not update the fixed observer pose, policy camera, telemetry, or events. Synchronizing recorded samples and handling missing data remain necessary for PRD P0-06.

## Checks and limitations

- `node tests/browser/playback.mjs`: passed. Exercises elapsed time, pause, speeds, steps, seeks, invalid inputs, both boundaries, end stopping, keyboard shortcuts and controls using a DOM stand-in.
- `node tests/browser/panel-controls.cjs`: passed.
- `node tests/browser/workstation.cjs`: could not launch: the Playwright Chromium executable is absent from its browser cache. Rendered layout, native keyboard behavior and screenshots remain unverified. Install the matching browser on a suitable host and rerun this check, then inspect transport at desktop and narrow widths.
