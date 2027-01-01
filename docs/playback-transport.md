# Synthetic playback transport

The workstation exposes a synthetic 0–10 s simulation-time cursor, initially paused. The transport API represents cursor, duration, step, seek and monotonic-clock callback values in milliseconds (`cursorMs`, `durationMs`, `stepMs`, `seek(valueMs)`, `nowMs()`); speed is a dimensionless multiplier. Play/pause advances it using elapsed browser monotonic time at 0.5×, 1×, 2× or 4×. Step pauses and advances 100 ms; seeking clamps to the fixture bounds. Playback stops at the end; seek back to resume. The range control supports native keyboard seeking, and outside controls Space toggles playback, Right arrow steps, and Home/End seek to bounds. Controls use native buttons, a select and a range input; their keyboard behavior follows the browser's native controls ([HTML input specification](https://html.spec.whatwg.org/multipage/input.html#range-state-(type=range))). Elapsed time uses the browser's monotonic [performance clock](https://www.w3.org/TR/hr-time-3/#sec-monotonic-clock), whose values and subtraction are in milliseconds.

The timeline plots synthetic local NED down position in metres against fixture simulation time in seconds. Amber ticks mark synthetic events; labeled sample and event buttons seek the shared cursor. The selected readout shows a value only at an exact finite sample timestamp, with an explicit missing state elsewhere; lines do not bridge the intentionally missing 4 s sample. No interpolation or freshness assumption is made. These values and events are illustrative, not recorded flight data.

This is a synthetic fixture, not a recording player or live simulation. The cursor does not update the fixed observer pose, policy camera, or inspector telemetry. Synchronizing recorded samples and other views remains necessary for PRD P0-06.

## Checks and limitations

- `node tests/browser/playback.mjs`: passed. Exercises elapsed time, pause, speeds, steps, seeks, invalid inputs, both boundaries, end stopping, keyboard shortcuts and controls using a DOM stand-in.
- `node tests/browser/panel-controls.cjs`: passed.
- `node tests/browser/workstation.cjs`: could not launch: the Playwright Chromium executable is absent from its browser cache. Rendered layout, native keyboard behavior and screenshots remain unverified. Install the matching browser on a suitable host and rerun this check, then inspect transport at desktop and narrow widths.

## Timeline increment checks

- `node tests/browser/timeline.mjs`: passed; checks selection of events and missing samples, exact-time lookup, gaps and markers.
- `node tests/browser/playback.mjs` and `node tests/browser/panel-controls.cjs`: passed.
- `node tests/browser/workstation.cjs`: could not launch because the Playwright Chromium executable is absent. Rendered plot, responsive layout and native keyboard behavior remain unverified; install the matching browser and rerun.
- Next: connect timestamped recorded telemetry and events, define sample freshness from their contract, and synchronize the remaining views before claiming replay acceptance.

## Failure bookmarks

The synthetic timeline includes separately labeled timeout (3 s), tracking loss (4 s), and modeled collision (7 s) bookmarks, expressed in milliseconds relative to the fixture's simulation-time origin. These are hand-authored examples, not detected events or flight evidence. Selecting a bookmark seeks the shared cursor to its exact event time, independently of telemetry availability; the selected readout reports missing telemetry without substituting a neighboring sample. Markers and buttons retain distinct entries even if event times coincide. Native button behavior is defined by the [HTML button specification](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element).

Evidence, 2027-01-01 11:47 UTC: `node tests/browser/timeline.mjs`, `node tests/browser/playback.mjs`, and `node tests/browser/panel-controls.cjs` passed. The timeline test selects each failure bookmark with missing telemetry and verifies its timestamp and label. This fixture is not connected to recorded events or an actual simulator; recorded event ingestion, synchronized replay, and rendered browser verification remain future work.
