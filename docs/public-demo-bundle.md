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

The checks only validate shape and the presence of declarations. They do not verify the source URL, recording identity, copyright ownership, license, attribution compliance, or that the sample values really came from the named recording. Publishers must clear and review rights before distributing a bundle. The bundled scene and camera illustration remain synthetic, and the demo only consumes position samples; it is not a synchronized replay of the recorded camera or telemetry streams. The synthetic fixture remains the initial fallback and is labeled in the page.

Evidence recorded 2027-01-01 19:47 UTC: `node --test tests/web/demo.test.mjs` passed 2 tests, validating accepted and rejected bundle shapes and NED-to-ENU sample selection. `npm run build` could not run because `node_modules/three/build/three.module.js` is absent. This is schema/control evidence only; no rights-cleared recording was supplied, browser interaction was not exercised, and no recorded flight or simulator replay was validated.
