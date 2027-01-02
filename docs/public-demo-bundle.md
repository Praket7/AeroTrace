# Public demo recorded input bundle

The public demo at `/web/demo.html` accepts a local UTF-8 JSON file with this small version 1 shape:

```json
{
  "schema_version": 1,
  "evidence_kind": "recorded",
  "provenance": {"recording_id": "example-run-01", "source_url": "https://publisher.example/recording"},
  "rights": {"license": "CC BY 4.0", "redistribution": "Redistribution permitted with attribution"},
  "samples": [[0, [0, 0, -3]], [1000, [1, 0, -3]]]
}
```

Each sample is `[elapsed_time_ms, [north_m, east_m, down_m]]` in local NED coordinates. Times must be strictly increasing safe integers; coordinates must be finite numbers. The demo selects exact samples and converts NED positions to the observer's ENU convention. It does not infer missing data. The chosen file is read locally by the page and is not uploaded. The loader displays the recording ID, source URL, license and redistribution text.

The browser importer accepts files up to 8 MiB, at most 100,000 samples, recording IDs up to 200 characters, license labels up to 200 characters, redistribution declarations up to 1,000 characters, and HTTPS source URLs up to 2,048 characters. Times are nonnegative, strictly increasing safe integers in milliseconds. These limits bound local parsing and iteration; they are not a guarantee that the page can render every accepted file smoothly on every device.

The checks validate bundle shape and declaration presence only. They do not verify the source URL's content, recording identity, copyright ownership, license validity, attribution compliance, redistribution permission, or that sample values came from the named recording. A rights declaration is a submitter-provided statement, not a legal determination or permission grant. Publishers must clear and review rights before distributing a bundle. The chosen file is read in the browser and is not uploaded. The bundled scene and camera illustration remain synthetic, and the demo only consumes position samples; it is not a synchronized replay of the recorded camera or telemetry streams. The synthetic fixture is labeled as the active fallback, including after a rejected import. A new file selection stops playback; overlapping reads use the latest selection only.

Evidence recorded 2027-01-01: `node --test tests/web/demo.test.mjs` passed 4 tests, covering sample selection, bundle validation boundaries, page labels, and importer guards/state recovery. `git diff --check` passed. Browser interaction and `npm run build` were not run because `node_modules` and Playwright are absent in this checkout. This is schema/control evidence only; no rights-cleared recording was supplied, and no recorded flight or simulator replay was validated.
